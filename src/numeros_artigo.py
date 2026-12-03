"""Números do artigo que combinam fontes e não aparecem prontos em diagnostico.md.

Usa a rodada (em geral resultados/consolidado), a verificação manual (dados/verificacao_manual.csv) e a
mesma classificação por palavras-chave da descoberta (descobrir_portais.categorias), aplicada também aos
títulos dos conjuntos do dados.gov.br.

Uso:
    python src/numeros_artigo.py --rodada resultados/consolidado
Saída: <rodada>/numeros_artigo.md (Tabelas 1, 2, 3 e 5 e os números do texto da seção 4). Os demais números
estão em diagnostico.md, cobertura_canonica.md, tabelas_artigo.md e instabilidade.md.
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from descobrir_portais import categorias  # noqa: E402
from diagnostico import ACADEMICAS, categoria_formato, kappa, macro_grupo, md, normaliza_formato  # noqa: E402

COM_DADOS = {"ckan", "pagina_com_links"}
NOMES = {"cursos": "Cursos", "docentes": "Docentes", "discentes": "Discentes",
         "projetos_pesquisa": "Projetos de pesquisa e extensão", "unidades": "Unidades acadêmicas",
         "grupos_pesquisa": "Grupos de pesquisa", "monografias": "Monografias"}
TRIO = {"cursos", "docentes", "discentes"}


def licenca_cat(lic):
    l = str(lic).strip().lower() if pd.notna(lic) else ""
    if l in {"", "nan", "notspecified"}:
        return "não especificada ou ausente"
    if l in {"other-open", "other-pd"}:
        return "genérica (outra aberta / domínio público)"
    if any(k in l for k in ("nc", "não comercial", "nao comercial", "closed", "uk-ogl", "gfdl")):
        return "outras"
    if l.startswith(("cc-", "odc-")) or "creative commons" in l or l in {"cc-by", "cc-zero"}:
        return "Creative Commons ou Open Data Commons"
    return "outras"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodada", required=True)
    ap.add_argument("--manual", default="dados/verificacao_manual.csv")
    ap.add_argument("--referencia", help="data de referência para a atualidade (padrão: hoje)")
    a = ap.parse_args()
    rod = Path(a.rodada)
    out = [f"# Números do artigo — {rod.name}", ""]

    r = pd.read_csv(rod / "descoberta/resumo.csv")
    if "situacao" not in r.columns:
        r["situacao"] = "em_funcionamento"
    func = r[r.situacao == "em_funcionamento"].set_index("sigla")
    c = pd.read_csv(rod / "descoberta/catalogo.csv", low_memory=False)
    c = c[c.sigla.isin(func.index)]
    g = pd.read_csv(rod / "dados_gov_br/resumo.csv").set_index("sigla").reindex(func.index)
    cg = pd.read_csv(rod / "dados_gov_br/conjuntos.csv")
    cg = cg[cg.sigla.isin(func.index) & (cg.dados_abertos == True)]  # noqa: E712

    # ---- Tabela 1: presença, com a verificação manual
    portal = func.status_descoberta.isin(COM_DADOS)
    man = Path(a.manual)
    achados_manual = []
    if man.exists():
        m = pd.read_csv(man).set_index("sigla")
        extra = m.index[(m.tem_portal_proprio == "sim") & ~portal.reindex(m.index, fill_value=False)]
        achados_manual = sorted(set(extra) & set(func.index))
        portal.loc[achados_manual] = True
    gov = g.n_conjuntos.fillna(0) > 0
    classe = pd.Series("Nenhum", index=func.index)
    classe[portal & gov] = "Portal próprio e dados.gov.br"
    classe[~portal & gov] = "Só no dados.gov.br"
    classe[portal & ~gov] = "Só no portal próprio"
    t1 = pd.crosstab(func.tipo, classe, margins=True, margins_name="Total")
    out += ["## Tabela 1 — presença (com verificação manual)", md(t1),
            f"Portal próprio encontrado só na verificação manual: {', '.join(achados_manual) or 'nenhuma'}.",
            f"Sem dado aberto em nenhum dos dois locais: {', '.join(sorted(classe.index[classe == 'Nenhum']))}.", ""]
    univ = func.tipo == "Universidade"
    out += [f"Universidades com dado aberto (portal próprio ou dados.gov.br): "
            f"{int((univ & (portal | gov)).sum())} de {int(univ.sum())}; com portal próprio com dados: "
            f"{int((univ & portal).sum())}.",
            f"Status automático dos portais próprios: {func.status_descoberta.value_counts().to_dict()}.", ""]

    # ---- Volume no dados.gov.br
    por_inst = cg.groupby("sigla").size()
    out += [f"dados.gov.br: {len(cg)} conjuntos abertos em {por_inst.size} instituições; mediana por instituição "
            f"{por_inst.median():g}; não abertos: {int(g.n_conjuntos_nao_abertos.fillna(0).sum())}.", ""]

    # ---- Criação recente (portais CKAN)
    ck = c[c.fonte == "ckan"]
    pac = ck.drop_duplicates(["sigla", "pacote_id"])
    ano = pd.to_datetime(pac.pacote_criado, errors="coerce", utc=True).dt.year
    out += [f"Conjuntos CKAN criados em 2024 ou depois: {int((ano >= 2024).sum())} de {len(pac)} "
            f"({100 * (ano >= 2024).mean():.1f}%).", ""]

    # ---- Sobreposição: conjuntos do dados.gov.br com o mesmo título de um conjunto do portal CKAN próprio
    def norm(t):
        t = "".join(ch for ch in unicodedata.normalize("NFKD", str(t)) if not unicodedata.combining(ch)).lower()
        return re.sub(r"[^a-z0-9]+", " ", t).strip()
    tp = pac.assign(t=pac.pacote_titulo.map(norm)).groupby("sigla").t.apply(set)
    tg = cg.assign(t=cg.titulo.map(norm)).groupby("sigla").t.apply(set)
    ambos = sorted(set(tp.index) & set(tg.index))
    sob = pd.DataFrame([(s_, len(tg[s_]), len(tg[s_] & tp[s_])) for s_ in ambos], columns=["sigla", "gov", "iguais"])
    sob["pct"] = 100 * sob.iguais / sob.gov
    baixa = sob[sob.pct < 200 / 3].sigla.tolist()
    out += [f"Sobreposição (títulos idênticos) nas {len(sob)} instituições com portal CKAN e dados.gov.br: "
            f"{int(sob.iguais.sum())} de {int(sob.gov.sum())} conjuntos federais ({100 * sob.iguais.sum() / sob.gov.sum():.1f}%); "
            f"mediana por instituição {sob.pct.median():.0f}%; abaixo de dois terços: {', '.join(baixa)}. "
            f"Conjuntos distintos estimados: {len(pac) + len(cg) - int(sob.iguais.sum())}.", ""]

    # ---- Escopo: portais próprios (catálogo) e dados.gov.br (títulos)
    cg = cg.assign(cats=cg.titulo.fillna("").map(lambda t: set(categorias(t))))
    out += [f"dados.gov.br: conjuntos com ao menos uma coleção acadêmica: {int(cg.cats.map(bool).sum())} de "
            f"{len(cg)} ({100 * cg.cats.map(bool).mean():.1f}%).", ""]
    e = c.assign(cat=c.categorias_sugeridas.fillna("").str.split(";")).explode("cat")
    inst_p = e[e.cat.isin(ACADEMICAS)].groupby("sigla").cat.apply(set)
    inst_g = cg.explode("cats").dropna(subset=["cats"]).groupby("sigla").cats.apply(set)
    linhas = []
    for cat in ["cursos", "docentes", "discentes", "projetos_pesquisa", "unidades", "grupos_pesquisa", "monografias"]:
        p = {s for s, v in inst_p.items() if cat in v}
        q = {s for s, v in inst_g.items() if cat in v}
        linhas.append([NOMES[cat], len(p), len(q), len(p | q), round(100 * len(p | q) / len(func), 1)])
    p = {s for s, v in inst_p.items() if TRIO <= v}
    q = {s for s, v in inst_g.items() if TRIO <= v}
    u = {s for s in func.index if TRIO <= (inst_p.get(s, set()) | inst_g.get(s, set()))}
    linhas.append(["Cursos, docentes e discentes", len(p), len(q), len(u), round(100 * len(u) / len(func), 1)])
    t2 = pd.DataFrame(linhas, columns=["Coleção", "Portal próprio", "dados.gov.br", "Em ao menos um", "%"])
    out += ["## Tabela 2 — instituições por coleção", md(t2.set_index("Coleção")),
            "(Cursos, docentes e discentes em ao menos um: as três coleções somando as duas fontes.)", ""]

    # ---- Grupos CKAN: percentual acadêmico pelas palavras-chave nos conjuntos com grupo
    if "grupos" in ck.columns:
        pg = ck.groupby(["sigla", "pacote_id"]).agg(
            grupos=("grupos", "first"),
            cats=("categorias_sugeridas", lambda s: set(";".join(s.fillna("")).split(";")) - {""}))
        pg["macros"] = pg.grupos.fillna("").astype(str).map(
            lambda x: {macro_grupo(y) for y in x.split(";") if y.strip()} - {""})
        com = pg[pg.macros.map(bool)]
        a_g = com.macros.map(lambda s: bool(s & {"ensino", "pesquisa", "extensao"}))
        a_k = com.cats.map(bool)
        out += [f"Conjuntos com grupo: {len(com)}; acadêmicos pelos grupos {100 * a_g.mean():.1f}%, "
                f"pelas palavras-chave {100 * a_k.mean():.1f}%; concordância {100 * (a_g == a_k).mean():.1f}%, "
                f"kappa {kappa(a_g, a_k):.2f}.", ""]

    # ---- Tabela 3: formatos (recursos dos portais próprios)
    f = c.assign(fmt=c.formato.map(normaliza_formato))
    f["cat"] = f.fmt.map(categoria_formato)
    t3 = f.groupby(["cat", "fmt"]).size().rename("recursos").reset_index().sort_values(
        ["cat", "recursos"], ascending=[True, False])
    out += ["## Tabela 3 — formatos", md(t3.set_index(["cat", "fmt"])),
            md(f.cat.value_counts().to_frame("recursos").assign(
                pct=lambda d: (100 * d.recursos / d.recursos.sum()).round(1))),
            f"Total de recursos (todas as fontes do catálogo): {len(f)}; fontes: {c.fonte.value_counts().to_dict()}.", ""]

    # ---- Tabela 5: licenças (conjuntos CKAN)
    lic = pac.licenca.map(licenca_cat).value_counts()
    out += ["## Tabela 5 — licenças (conjuntos CKAN)",
            md(lic.to_frame("conjuntos").assign(pct=lambda d: (100 * d.conjuntos / len(pac)).round(1))),
            f"Conjuntos com palavra-chave: {int((pac.pacote_n_tags.fillna(0) > 0).sum())} de {len(pac)} "
            f"({100 * (pac.pacote_n_tags.fillna(0) > 0).mean():.1f}%).", ""]

    # ---- Indicadores por instituição (mediana entre portais CKAN), para não deixar os portais maiores dominarem
    ck2 = ck.assign(cat=ck.formato.map(normaliza_formato).map(categoria_formato))
    pac2 = pac.assign(lic=pac.licenca.map(licenca_cat))
    ref = pd.Timestamp(a.referencia, tz="UTC") if a.referencia else pd.Timestamp.now(tz="UTC")
    pac2["velho"] = (ref - pd.to_datetime(pac2.pacote_modificado, errors="coerce", utc=True)).dt.days / 365.25 > 3
    acad = ck.groupby(["sigla", "pacote_id"]).categorias_sugeridas.apply(
        lambda s_: bool(set(";".join(s_.fillna("")).split(";")) - {""})).groupby("sigla").mean()
    ind = {"% recursos em formato aberto e estruturado": ck2.groupby("sigla").cat.apply(lambda s_: (s_ == "aberto e estruturado").mean()),
           "% conjuntos sem licença": pac2.groupby("sigla").lic.apply(lambda s_: (s_ == "não especificada ou ausente").mean()),
           "% conjuntos sem modificação há mais de 3 anos": pac2.groupby("sigla").velho.mean(),
           "% conjuntos acadêmicos": acad}
    out += ["## Mediana por instituição (portais CKAN)",
            md(pd.DataFrame({k: (100 * v).describe()[["count", "25%", "50%", "75%"]].round(1) for k, v in ind.items()}).T)]
    for nome, cond in (("sem licença", pac2.lic == "não especificada ou ausente"), ("mais de 3 anos", pac2.velho)):
        cont = pac2[cond].groupby("sigla").size().sort_values(ascending=False)
        maior = pac2.groupby("sigla").apply(lambda d: cond[d.index].mean())
        out += [f"Conjuntos {nome}: {int(cond.sum())}; maior portal: {int(cont.iloc[0])}; "
                f"portais com mais da metade nessa situação: {int((maior > 0.5).sum())}."]
    out += [""]

    # ---- Recursos de 2023 que falharam: a coleção continua publicada em 2026?
    aud = sorted(rod.glob("auditoria_*.csv"))
    aud = [x for x in aud if "novas" not in x.name]
    if aud:
        a23 = pd.read_csv(aud[0])
        a23["inst"] = a23.instituicao.str.upper()
        inconc = a23.status.astype(str).str.startswith(("erro_conexao", "timeout"))
        falha = a23[(a23.status != "ok") & ~inconc].copy()
        rid = falha.url_alvo.str.extract(r"resource_id=([0-9a-f-]{36})")[0].fillna(
            falha.url_alvo.str.extract(r"/resource/([0-9a-f-]{36})")[0])
        no_cat = rid.isin(set(c.recurso_id.dropna()))
        e2 = c.assign(cat=c.categorias_sugeridas.fillna("").str.split(";")).explode("cat")
        pres = set(zip(e2.sigla.str.upper(), e2.cat))
        mesma = pd.Series([(i, k) in pres for i, k in zip(falha.inst, falha.colecao)], index=falha.index)
        out += [f"Recursos de 2023 com falha confirmada: {len(falha)}; a instituição ainda publica a mesma coleção: "
                f"{int(mesma.sum())}; o próprio recurso continua no catálogo: {int(no_cat.sum())}; "
                f"coleção não encontrada: {int((~mesma).sum())}. Inconclusivos: {int(inconc.sum())}.", ""]

    (rod / "numeros_artigo.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
