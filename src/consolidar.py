"""Consolida várias rodadas de coleta numa rodada única e mede a instabilidade entre elas.

Regras (protocolo: um portal ou recurso só é indisponível se falhar em todas as rodadas):
  - Portal de cada instituição: vale o melhor resultado entre as rodadas
    (ckan > pagina_com_links > pagina_sem_links > nao_localizado); no empate, a rodada mais recente.
    O catálogo da instituição vem dessa mesma rodada.
  - Recursos auditados (os de 2023 e as coleções descobertas): vale o resultado legível ("ok") mais
    recente; se nenhuma rodada leu o recurso, vale o resultado mais recente.
  - dados.gov.br: vale a rodada mais recente em que a instituição teve conjuntos abertos; se nenhuma teve,
    a mais recente.

A saída tem a mesma estrutura de uma rodada (descoberta/, dados_gov_br/, auditoria_*.csv), então
diagnostico.py e gerar_resultados.py rodam sobre ela sem mudanças. Também grava:
  - instabilidade_portais.csv: status de descoberta de cada instituição em cada rodada;
  - instabilidade_recursos.csv: status de cada recurso auditado em cada rodada;
  - instabilidade.md: resumo.

Uso:
    python src/consolidar.py resultados/2026-12-01 resultados/2026-12-04 resultados/2026-12-08 \\
        --saida-dir resultados/consolidado
    python src/consolidar.py --todas --saida-dir resultados/consolidado   # todas as pastas de resultados/
"""
import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd

ORDEM_PORTAL = {"ckan": 3, "pagina_com_links": 2, "pagina_sem_links": 1, "nao_localizado": 0}
INCONCLUSIVO = {"erro_conexao", "timeout"}


def ler(caminho, **kw):
    return pd.read_csv(caminho, low_memory=False, **kw) if caminho.exists() else None


def data_rodada(pasta):
    """Data da rodada (AAAA-MM-DD) a partir de ambiente.txt ou do nome da pasta."""
    amb = pasta / "ambiente.txt"
    if amb.exists():
        for linha in amb.read_text(encoding="utf-8").splitlines():
            if linha.startswith("data_coleta:"):
                return linha.split(":", 1)[1].strip()[:10]
    return pasta.name[:10]


def ordenar_rodadas(pastas):
    """Ordena por data e, no mesmo dia, pelo horário de início registrado em ambiente.txt."""
    def chave(p):
        inicio = ""
        amb = p / "ambiente.txt"
        if amb.exists():
            for linha in amb.read_text(encoding="utf-8").splitlines():
                if linha.startswith("inicio_utc:"):
                    inicio = linha.split(":", 1)[1].strip()
        return (data_rodada(p), inicio, p.name)
    return sorted(pastas, key=chave)


def escolher_recursos(tabelas, chave):
    """Para cada recurso (chave), o 'ok' mais recente; senão, o resultado mais recente."""
    todas = pd.concat(tabelas, ignore_index=True)
    todas["_ok"] = todas.status.eq("ok")
    todas = todas.sort_values(["_ok", "_ordem"])
    escolhidos = todas.groupby(chave, as_index=False).tail(1)
    return escolhidos.drop(columns=["_ok"]).sort_values(chave)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rodadas", nargs="*", help="pastas das rodadas")
    ap.add_argument("--todas", action="store_true", help="usar todas as rodadas em resultados/")
    ap.add_argument("--saida-dir", default="resultados/consolidado")
    ap.add_argument("--sem-diagnostico", action="store_true", help="não rodar diagnostico.py ao final")
    a = ap.parse_args()

    saida = Path(a.saida_dir)
    if a.todas:
        pastas = [p for p in Path("resultados").iterdir()
                  if p.is_dir() and (p / "descoberta/resumo.csv").exists() and p.resolve() != saida.resolve()]
    else:
        pastas = [Path(p) for p in a.rodadas]
    pastas = ordenar_rodadas(pastas)
    if len(pastas) < 1:
        sys.exit("Nenhuma rodada informada.")
    nomes = [p.name for p in pastas]
    print("Rodadas, da mais antiga para a mais recente:", ", ".join(nomes))

    (saida / "descoberta").mkdir(parents=True, exist_ok=True)

    # ---- Descoberta: melhor status por instituição
    resumos, catalogos = [], {}
    for i, p in enumerate(pastas):
        r = ler(p / "descoberta/resumo.csv")
        r["_ordem"], r["_rodada"] = i, p.name
        r["_rank"] = r.status_descoberta.map(ORDEM_PORTAL).fillna(0)
        resumos.append(r)
        catalogos[p.name] = ler(p / "descoberta/catalogo.csv")
    todos = pd.concat(resumos, ignore_index=True)
    escolha = todos.sort_values(["_rank", "_ordem"]).groupby("sigla").tail(1)
    rodada_de = dict(zip(escolha.sigla, escolha._rodada))
    escolha.drop(columns=["_ordem", "_rodada", "_rank"]).sort_values("sigla").to_csv(
        saida / "descoberta/resumo.csv", index=False)
    partes = [catalogos[rod][catalogos[rod].sigla == sig] for sig, rod in rodada_de.items()
              if catalogos.get(rod) is not None]
    pd.concat(partes, ignore_index=True).to_csv(saida / "descoberta/catalogo.csv", index=False)

    piv = todos.pivot_table(index="sigla", columns="_rodada", values="status_descoberta", aggfunc="first")
    piv = piv[[n for n in nomes if n in piv.columns]]
    piv["status_consolidado"] = piv.index.map(lambda s: escolha.set_index("sigla").status_descoberta[s])
    piv["rodada_usada"] = piv.index.map(rodada_de)
    piv["instavel"] = piv[[n for n in nomes if n in piv.columns]].nunique(axis=1) > 1
    piv.to_csv(saida / "instabilidade_portais.csv")

    # ---- Auditorias: o 'ok' mais recente de cada recurso
    linhas_inst = []
    for prefixo, chave in (("auditoria_novas", ["instituicao", "colecao"]), ("auditoria", ["instituicao", "colecao"])):
        tabelas = []
        for i, p in enumerate(pastas):
            arqs = sorted(f for f in p.glob(f"{prefixo}_*.csv")
                          if not (prefixo == "auditoria" and f.name.startswith("auditoria_novas")))
            if not arqs:
                continue
            t = pd.read_csv(arqs[0], low_memory=False)
            t["_ordem"], t["_rodada"] = i, p.name
            tabelas.append(t)
        if not tabelas:
            continue
        esc = escolher_recursos(tabelas, chave)
        esc.drop(columns=["_ordem"]).rename(columns={"_rodada": "rodada_usada"}).to_csv(
            saida / f"{prefixo}_consolidado.csv", index=False)
        todas = pd.concat(tabelas, ignore_index=True)
        pv = todas.pivot_table(index=chave, columns="_rodada", values="status", aggfunc="first")
        pv = pv[[n for n in nomes if n in pv.columns]]
        pv["n_ok"] = (pv == "ok").sum(axis=1)
        pv["n_rodadas"] = pv[[n for n in nomes if n in pv.columns]].notna().sum(axis=1)
        pv.insert(0, "conjunto", "recursos_2023" if prefixo == "auditoria" else "colecoes_descobertas")
        linhas_inst.append(pv.reset_index())
    if linhas_inst:
        rec = pd.concat(linhas_inst, ignore_index=True)
        rec.to_csv(saida / "instabilidade_recursos.csv", index=False)

    # ---- dados.gov.br: a rodada mais recente com conjuntos abertos
    gov = []
    for i, p in enumerate(pastas):
        g = ler(p / "dados_gov_br/resumo.csv")
        if g is not None:
            g["_ordem"], g["_rodada"] = i, p.name
            gov.append(g)
    if gov:
        (saida / "dados_gov_br").mkdir(exist_ok=True)
        gt = pd.concat(gov, ignore_index=True)
        gt["_tem"] = gt.n_conjuntos.fillna(0) > 0
        esc = gt.sort_values(["_tem", "_ordem"]).groupby("sigla").tail(1)
        rod_gov = dict(zip(esc.sigla, esc._rodada))
        esc.drop(columns=["_ordem", "_rodada", "_tem"]).sort_values("sigla").to_csv(
            saida / "dados_gov_br/resumo.csv", index=False)
        for nome in ("conjuntos.csv", "correspondencia.csv"):
            partes = []
            pasta_de = {p.name: p for p in pastas}
            cache = {}
            for sig, rod in rod_gov.items():
                if rod not in cache:
                    cache[rod] = ler(pasta_de[rod] / "dados_gov_br" / nome)
                t = cache[rod]
                if t is not None:
                    partes.append(t[t.sigla == sig])
            if partes:
                pd.concat(partes, ignore_index=True).to_csv(saida / "dados_gov_br" / nome, index=False)

    # ---- ambiente e resumo da instabilidade
    referencia = max(data_rodada(p) for p in pastas)
    (saida / "ambiente.txt").write_text(
        "consolidado de: " + ", ".join(nomes) + f"\ndata_coleta: {referencia}\n", encoding="utf-8")

    func = escolha[escolha.get("situacao", pd.Series("em_funcionamento", index=escolha.index))
                   .fillna("em_funcionamento") == "em_funcionamento"].sigla
    pf = piv[piv.index.isin(func)]
    md = [f"# Instabilidade entre rodadas ({len(nomes)} rodadas: {', '.join(nomes)})", "",
          f"Instituições em funcionamento com status de portal diferente entre rodadas: "
          f"{int(pf.instavel.sum())} de {len(pf)}.", ""]
    if pf.instavel.any():
        md += [pf[pf.instavel].drop(columns=["instavel"]).to_markdown(), ""]
    if linhas_inst:
        for conj, sub in rec.groupby("conjunto"):
            n = len(sub)
            sempre = int((sub.n_ok == sub.n_rodadas).sum())
            nunca = int((sub.n_ok == 0).sum())
            md += [f"## {conj}", f"Recursos: {n}. Legíveis em todas as rodadas em que foram auditados: {sempre}; "
                   f"em algumas: {n - sempre - nunca}; em nenhuma: {nunca}.", ""]
    (saida / "instabilidade.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    # ---- tabelas e diagnóstico da rodada consolidada
    if not a.sem_diagnostico:
        py = sys.executable
        aud, nov = saida / "auditoria_consolidado.csv", saida / "auditoria_novas_consolidado.csv"
        if aud.exists() and nov.exists():
            subprocess.run([py, "src/gerar_resultados.py", "--auditoria", str(aud), "--novas", str(nov),
                            "--resumo", str(saida / "descoberta/resumo.csv"),
                            "--saida", str(saida / "tabelas_artigo.md")], check=True, stdout=subprocess.DEVNULL)
        subprocess.run([py, "src/diagnostico.py", "--rodada", str(saida), "--saida", str(saida / "diagnostico"),
                        "--referencia", referencia], check=True, stdout=subprocess.DEVNULL)
        print(f"Diagnóstico consolidado em {saida}/diagnostico.md (referência {referencia})")


if __name__ == "__main__":
    main()
