"""Gera as tabelas do artigo a partir dos CSVs da coleta.

Uso:
    python gerar_resultados.py --auditoria auditoria_AAAA-MM-DD.csv \
        --novas auditoria_novas_AAAA-MM-DD.csv --resumo descoberta/resumo.csv \
        --saida tabelas_artigo.md

Rode de novo a cada rodada de coleta; os números do manuscrito saem daqui.
"""
import argparse
import pandas as pd

# Instituições do protótipo de 2020 (Costa et al., Ci.Inf. v.49 n.3)
ONDA_2020 = ("IFC IFFAR IFMA IFMS IFPA IFPB IFPI IFRN IFS UFCA UFCSPA UFERSA UFFS UFMA "
             "UFMS UFOB UFOP UFPB UFPEL UFPI UFRN UFSJ UFV UNIFESSPA UNIRIO").split()


def classe(status):
    if status == "ok":
        return "Acessível e legível"
    if status in ("erro_conexao", "timeout"):
        return "Sem conexão ou tempo esgotado (inconclusivo)"
    if status == "dominio_inexistente":
        return "Domínio inexistente (portal desativado)"
    if status == "http_404":
        return "Recurso inexistente (404)"
    if str(status).startswith("http_5"):
        return "Erro do servidor (5xx)"
    if str(status).startswith("http_4"):
        return "Acesso negado/requisição inválida (4xx)"
    return "Formato ilegível ou outro"


def md(df):
    return df.to_markdown()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--auditoria", required=True)
    ap.add_argument("--novas", required=True)
    ap.add_argument("--resumo", required=True)
    ap.add_argument("--saida", default="tabelas_artigo.md")
    a_ = ap.parse_args()

    a = pd.read_csv(a_.auditoria)
    b = pd.read_csv(a_.novas)
    r = pd.read_csv(a_.resumo)
    out = []

    # T1: persistência dos 121 recursos usados no ETL de 2023
    a["classe"] = a.status.map(classe)
    t = pd.crosstab(a.classe, a.colecao, margins=True, margins_name="Total")
    out += ["## Persistência dos recursos de 2023", md(t)]
    out.append(f"Instituições com ao menos um recurso de 2023 legível: "
               f"{a[a.status=='ok'].instituicao.nunique()} de {a.instituicao.nunique()}")

    # T2: descoberta por tipo
    t = pd.crosstab(r.tipo, r.status_descoberta, margins=True, margins_name="Total")
    out += ["## Descoberta de portais por tipo de instituição", md(t)]

    # T3: qualidade dos recursos legíveis
    ok = pd.concat([a[a.status == "ok"].assign(origem="Recursos de 2023"),
                    b[b.status == "ok"].assign(origem="Recursos descobertos em 2026")], ignore_index=True)
    ok["ano_mod"] = pd.to_datetime(ok.ultima_modificacao, errors="coerce", utc=True).dt.year
    q = ok.groupby("origem").agg(
        n=("status", "size"),
        registros_mediana=("total_registros", "median"),
        vazias_mediana=("pct_celulas_vazias", "median"),
        cobertura_mediana=("cobertura_canonica", "median"),
        cobertura_ge_50=("cobertura_canonica", lambda s: round(100 * (s >= 0.5).mean(), 1)),
        com_data=("ano_mod", lambda s: int(s.notna().sum())),
        atualizado_desde_2024=("ano_mod", lambda s: int((s >= 2024).sum())),
        ssl_invalido=("ssl_invalido", lambda s: int(s.fillna(False).astype(bool).sum())),
    ).T
    out += ["## Indicadores de qualidade dos recursos legíveis", md(q)]
    fmt = pd.crosstab(ok.formato.fillna("?"), ok.origem)
    out += ["## Formatos", md(fmt)]

    # T4: cobertura por coleção (instituições distintas com dado legível)
    cov = ok.groupby("colecao").instituicao.nunique().rename("instituicoes")
    out += ["## Instituições com dado legível por coleção (2026)", md(cov.to_frame())]
    okset = set(ok.instituicao)
    out.append(f"Instituições com ao menos uma coleção legível: {len(okset)}")

    # T5: painel das 25 instituições de 2020
    rows = []
    for s in ONDA_2020:
        k = s.lower()
        st = r.loc[r.sigla == s, "status_descoberta"]
        sa = a[a.instituicao == k].status
        rows.append({"sigla": s,
                     "descoberta_2026": st.iloc[0] if len(st) else "-",
                     "status_recursos_2023": ",".join(sorted(set(sa))) or "-",
                     "dado_legivel_2026": k in okset})
    p = pd.DataFrame(rows).set_index("sigla")
    out += ["## Painel das 25 instituições de 2020", md(p),
            f"Com dado legível em 2026: {int(p.dado_legivel_2026.sum())} de 25"]

    with open(a_.saida, "w", encoding="utf-8") as f:
        f.write("\n\n".join(map(str, out)) + "\n")
    print("\n\n".join(map(str, out)))


if __name__ == "__main__":
    main()
