"""Diagnóstico do estado atual dos dados abertos das instituições federais de ensino.

Lê os arquivos de uma rodada de coleta e gera:
  - <saida>.md: tabelas agregadas usadas no artigo;
  - <saida>_instituicoes.csv: indicadores por instituição (material suplementar).

Uso:
    python src/diagnostico.py --rodada resultados/AAAA-MM-DD --saida resultados/AAAA-MM-DD/diagnostico
"""
import argparse
import re
from pathlib import Path

import pandas as pd

# Categoria do formato do recurso
ABERTO = "aberto e estruturado"
PROPRIETARIO = "planilha proprietária"
NAO_ESTRUTURADO = "não estruturado"
SEM_FORMATO = "não informado"
CATEGORIA_FORMATO = {
    **dict.fromkeys(["csv", "json", "xml", "ods", "geojson", "tsv", "zip+csv", "api", "parquet",
                     "rdf", "ttl", "jsonld"], ABERTO),
    **dict.fromkeys(["xls", "xlsx", "xlsm"], PROPRIETARIO),
}
# Grafias encontradas nos catálogos que correspondem a formatos conhecidos
SINONIMOS = {"cvs": "csv", "cvc": "csv", "slsx": "xlsx", "xlxx": "xlsx", "osd": "ods",
             "opendocumento": "odt"}
ACADEMICAS = ["cursos", "docentes", "discentes", "projetos_pesquisa", "grupos_pesquisa",
              "monografias", "unidades"]
LICENCAS_VAZIAS = {"", "notspecified", "other-closed", "nan"}

# Grupos CKAN (classificação da própria instituição) -> macrocategorias. A ordem importa: a primeira que casar.
MACRO_GRUPOS = [
    # casos que os termos temáticos classificariam errado
    ("gestao", r"tecnologia da informacao|\bti\b|avaliac\w* institucion|registro de preco"),
    # siglas de pró-reitorias e unidades primeiro, porque são mais específicas que os termos temáticos
    ("pesquisa", r"\b(prppi|proppi|proeppi|prpg|propesp|propg|prpi|propit|ppgi)\b|pesquis|inova|cienci|"
                 r"tecnolog|iniciacao|pos-?gradua|stricto|incubadora|maker"),
    ("extensao", r"\b(proex|proexc|proext|proec)\b|extens|cultur|comunidade"),
    ("ensino", r"\b(proen|prograd|preg|proeg|prgrad)\b|ensino|gradua|educa|academ|\bcurso|\balun|discent|"
               r"estudant|docent|professor|\bead\b|matricul|egress|estagio|processo seletivo|candidato|vestibular"),
    ("gestao", r"\b(proad|prdi|progeti|dgp|progep|progesp|proplan|consepe|consuni|consad|compec|ascom|cppad)\b|"
               r"conselho|admin|gest|recursos humanos|pesso|servidor|terceiriz|orcament|financ|licita|contrat|"
               r"convenio|patrimon|institucional|governan|transparen|planejament|infraestrutura|compra|despesa|"
               r"receita|diaria|auditoria|ouvidoria|corregedor|obras|almoxarif|materia|protocolo|frota|concurso|"
               r"arquivo|comunicac"),
]
ACADEMICAS_MACRO = {"ensino", "pesquisa", "extensao"}


def macro_grupo(nome):
    n = re.sub(r"\s+", " ", "".join(ch for ch in __import__("unicodedata").normalize("NFKD", str(nome))
                                     if not __import__("unicodedata").combining(ch)).lower()).strip()
    if not n:
        return ""
    for macro, rx in MACRO_GRUPOS:
        if re.search(rx, n):
            return macro
    return "outros"


def kappa(a, b):
    """Kappa de Cohen para duas classificações binárias (listas de bool)."""
    n = len(a)
    if not n:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def normaliza_formato(fmt):
    """Reduz grafias como '.csv', 'csv.', '*csv' ou 'cvs' ao formato canônico."""
    if pd.isna(fmt):
        return ""
    f = str(fmt).strip().lower()
    if f == "zip+csv":
        return f
    f = re.sub(r"[^a-z0-9]", "", f)
    return SINONIMOS.get(f, f)


def categoria_formato(fmt):
    """Aberto e estruturado, planilha proprietária, não estruturado (PDF, DOC, TXT, HTML...) ou não informado."""
    if not fmt:
        return SEM_FORMATO
    return CATEGORIA_FORMATO.get(fmt, NAO_ESTRUTURADO)


def md(df):
    return df.to_markdown()


def resumo_num(s):
    s = s.dropna()
    return pd.Series({"n": len(s), "media": round(s.mean(), 1), "mediana": s.median(),
                      "min": s.min(), "max": s.max()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodada", required=True, help="pasta da rodada (resultados/<data>)")
    ap.add_argument("--saida", required=True, help="prefixo dos arquivos de saída")
    ap.add_argument("--referencia", help="data de referência para atualidade (padrão: data da coleta)")
    a = ap.parse_args()
    rod = Path(a.rodada)

    r = pd.read_csv(rod / "descoberta/resumo.csv")
    c = pd.read_csv(rod / "descoberta/catalogo.csv", low_memory=False)
    novas = sorted(rod.glob("auditoria_novas_*.csv"))
    b = pd.read_csv(novas[0]) if novas else pd.DataFrame()

    if "situacao" not in r.columns:
        r["situacao"] = "em_funcionamento"
    func = r[r.situacao == "em_funcionamento"].copy()
    sig_func = set(func.sigla)
    c = c[c.sigla.isin(sig_func)].copy()
    tipo = dict(zip(r.sigla, r.tipo))
    c["tipo"] = c.sigla.map(tipo)
    ref = pd.Timestamp(a.referencia, tz="UTC") if a.referencia else pd.Timestamp.now(tz="UTC")

    out = [f"# Diagnóstico — rodada {rod.name}",
           f"Instituições em funcionamento: {len(func)} "
           f"({(func.tipo == 'Universidade').sum()} universidades, {(func.tipo == 'Instituto').sum()} institutos). "
           f"Fora do denominador: {', '.join(r[r.situacao != 'em_funcionamento'].sigla)}."]

    # 1. Presença de portal
    t = pd.crosstab(func.tipo, func.status_descoberta, margins=True, margins_name="Total")
    out += ["## 1. Ponto de publicação localizado", md(t)]

    # 1b. Portal próprio x dados.gov.br
    dg = rod / "dados_gov_br/resumo.csv"
    if dg.exists():
        g = pd.read_csv(dg)
        g = g[g.sigla.isin(sig_func)].set_index("sigla")
        f2 = func.set_index("sigla")
        proprio = f2.status_descoberta.isin(["ckan", "pagina_com_links"]).map({True: "portal com dados", False: "sem portal com dados"})
        gov = (g.n_conjuntos.reindex(f2.index).fillna(0) > 0).map({True: "com conjuntos no dados.gov.br",
                                                                 False: "sem conjuntos no dados.gov.br"})
        out += ["## 1b. Portal próprio x dados.gov.br",
                md(pd.crosstab(proprio, gov, margins=True, margins_name="Total")),
                f"Conjuntos abertos no dados.gov.br: {int(g.n_conjuntos.sum())}; catalogados mas não abertos: "
                f"{int(g.get('n_conjuntos_nao_abertos', pd.Series(dtype=float)).sum())}."]
        cj = rod / "dados_gov_br/conjuntos.csv"
        if cj.exists():
            cg = pd.read_csv(cj)
            cg = cg[cg.sigla.isin(sig_func) & (cg.get("dados_abertos", True) == True)]  # noqa: E712
            dt = pd.to_datetime(cg.ultima_atualizacao_dados, errors="coerce", dayfirst=True, utc=True)
            idade_g = (ref - dt).dt.days / 365.25
            tg = pd.cut(idade_g, [-1, 1, 2, 3, 100], labels=["≤ 1 ano", "1–2 anos", "2–3 anos", "> 3 anos"])
            tg = tg.value_counts().sort_index().to_frame("conjuntos")
            tg.loc["sem data"] = int(dt.isna().sum())
            tg["%"] = (100 * tg.conjuntos / tg.conjuntos.sum()).round(1)
            out += ["Última atualização dos dados (conjuntos abertos no dados.gov.br):", md(tg),
                    f"Indicador 'isAtualizado' do portal verdadeiro em {int((cg.is_atualizado == True).sum())} "  # noqa: E712
                    "conjuntos; o critério não é documentado na API e não corresponde à data de atualização."]

    # 2. Volume (portais CKAN catalogados)
    ck = c[c.fonte == "ckan"]
    conj = ck.groupby("sigla").pacote_id.nunique()
    rec = ck.groupby("sigla").size()
    vol = pd.DataFrame({t_: resumo_num(conj[[s for s in conj.index if tipo.get(s) == t_]])
                        for t_ in ("Universidade", "Instituto")})
    vol["Total"] = resumo_num(conj)
    out += ["## 2. Conjuntos de dados por instituição (portais CKAN)", md(vol),
            f"Total: {conj.sum()} conjuntos e {len(ck)} recursos em {conj.size} portais."]
    faixas = pd.cut(conj, [0, 10, 50, 100, 10_000], labels=["1–10", "11–50", "51–100", ">100"])
    out += [md(faixas.value_counts().sort_index().rename_axis("conjuntos").to_frame("instituições"))]

    # 3. Escopo temático
    pk = ck.groupby(["sigla", "pacote_id"]).agg(
        cats=("categorias_sugeridas", lambda s: set(";".join(s.fillna("")).split(";")) - {""}),
        tipo=("tipo", "first"))
    pk["academico"] = pk.cats.map(bool)
    out += ["## 3. Escopo temático",
            f"Conjuntos com ao menos uma coleção acadêmica: {pk.academico.sum()} de {len(pk)} "
            f"({100 * pk.academico.mean():.1f}%)."]
    e = c.assign(cat=c.categorias_sugeridas.fillna("").str.split(";")).explode("cat")
    e = e[e.cat.isin(ACADEMICAS)]
    t = e.groupby(["cat", "tipo"]).sigla.nunique().unstack(fill_value=0).reindex(ACADEMICAS, fill_value=0)
    t["Total"] = t.sum(axis=1)
    t["% das em funcionamento"] = (100 * t["Total"] / len(func)).round(1)
    out += ["Instituições com cada coleção (catálogo, classificação por palavras-chave):", md(t)]
    inst_cats = e.groupby("sigla").cat.apply(set)

    # 3b. Escopo pelos grupos CKAN e concordância com as palavras-chave
    if "grupos" in ck.columns:
        pg = ck.groupby(["sigla", "pacote_id"]).agg(
            grupos=("grupos", "first"),
            cats=("categorias_sugeridas", lambda s: set(";".join(s.fillna("")).split(";")) - {""}))
        pg["grupos"] = pg.grupos.fillna("").astype(str)
        pg["macros"] = pg.grupos.map(lambda g: {macro_grupo(x) for x in g.split(";") if x.strip()} - {""})
        com = pg[pg.macros.map(bool)]
        portais_com = com.reset_index().sigla.nunique()
        out += ["## 3b. Escopo pelos grupos CKAN (classificação da própria instituição)",
                f"Conjuntos com ao menos um grupo: {len(com)} de {len(pg)} ({100 * len(com) / max(len(pg), 1):.1f}%), "
                f"em {portais_com} de {conj.size} portais."]
        if len(com):
            dist = pd.Series([m for ms in com.macros for m in ms]).value_counts().to_frame("conjuntos")
            out += ["Macrocategorias dos grupos (um conjunto pode ter mais de uma):", md(dist)]
            acad_g = com.macros.map(lambda m: bool(m & ACADEMICAS_MACRO)).tolist()
            acad_k = com.cats.map(bool).tolist()
            conc = pd.crosstab(pd.Series(acad_g, name="grupos: acadêmico"), pd.Series(acad_k, name="palavras-chave: acadêmico"))
            acordo = sum(x == y for x, y in zip(acad_g, acad_k)) / len(acad_g)
            out += [f"Acadêmico pelos grupos: {sum(acad_g)} de {len(com)} ({100 * sum(acad_g) / len(com):.1f}%).",
                    "Concordância com a classificação por palavras-chave (conjuntos com grupo):", md(conc),
                    f"Concordância simples: {100 * acordo:.1f}%; kappa de Cohen: {kappa(acad_g, acad_k):.2f}."]
            nomes = pd.Series([x.strip() for g in com.grupos for x in g.split(";") if x.strip()])
            tabela_grupos = nomes.value_counts().rename_axis("grupo").to_frame("conjuntos")
            tabela_grupos["macrocategoria"] = [macro_grupo(g) for g in tabela_grupos.index]
            tabela_grupos.to_csv(f"{a.saida}_grupos.csv")
            out.append(f"Todos os nomes de grupo e a macrocategoria atribuída: {Path(a.saida).name}_grupos.csv")
    tres = sum({"cursos", "docentes", "discentes"} <= s for s in inst_cats)
    out.append(f"Instituições com cursos, docentes e discentes no catálogo: {tres}")

    # 4. Formatos e 5 estrelas
    c["formato_norm"] = c.formato.map(normaliza_formato)
    c["cat_formato"] = c.formato_norm.map(categoria_formato)
    grafias = c.formato.dropna().str.strip().str.lower().nunique()
    fmt = c.formato_norm.replace("", "(não informado)").value_counts().head(12).to_frame("recursos")
    est = c.cat_formato.value_counts().reindex([ABERTO, PROPRIETARIO, NAO_ESTRUTURADO, SEM_FORMATO],
                                               fill_value=0).to_frame("recursos")
    est["%"] = (100 * est.recursos / est.recursos.sum()).round(1)
    out += ["## 4. Formatos (por recurso)",
            f"Grafias distintas do campo formato: {grafias}; formatos após normalização: "
            f"{c.formato_norm[c.formato_norm != ''].nunique()}.", md(fmt),
            md(est),
            f"Recursos com API de consulta (datastore ativo): {int(c.datastore_active.astype(str).eq('True').sum())} "
            f"de {len(c)} ({100 * c.datastore_active.astype(str).eq('True').mean():.1f}%)."]

    # 5. Atualidade (por conjunto)
    ck = ck.copy()
    ck["mod"] = pd.to_datetime(ck.get("pacote_modificado", ck.ultima_modificacao), errors="coerce", utc=True)
    ck["cri"] = pd.to_datetime(ck.get("pacote_criado", ck.criado), errors="coerce", utc=True)
    pm = ck.groupby(["sigla", "pacote_id"]).agg(mod=("mod", "max"), cri=("cri", "min"))
    idade = (ref - pm["mod"]).dt.days / 365.25
    at = pd.cut(idade, [-1, 1, 2, 3, 100], labels=["≤ 1 ano", "1–2 anos", "2–3 anos", "> 3 anos"])
    t = at.value_counts().sort_index().to_frame("conjuntos")
    t["%"] = (100 * t.conjuntos / t.conjuntos.sum()).round(1)
    out += ["## 5. Atualidade (última modificação do conjunto)", md(t),
            "Conjuntos por ano de criação:", md(pm["cri"].dt.year.value_counts().sort_index().to_frame("conjuntos"))]
    ativos = pm[idade <= 1].reset_index().sigla.nunique()
    out.append(f"Instituições com ao menos um conjunto modificado nos últimos 12 meses: {ativos} de {conj.size} portais")

    # 6. Metadados
    if "licenca" in ck.columns:
        pmeta = ck.groupby(["sigla", "pacote_id"]).agg(
            lic=("licenca", "first"), desc=("pacote_tem_descricao", "first"), tags=("pacote_n_tags", "first"))
        lic_ok = ~pmeta.lic.fillna("").astype(str).str.strip().str.lower().isin(LICENCAS_VAZIAS)
        out += ["## 6. Metadados dos conjuntos",
                f"Com licença declarada: {lic_ok.sum()} de {len(pmeta)} ({100 * lic_ok.mean():.1f}%).",
                f"Com descrição: {pmeta.desc.fillna('').astype(str).eq('True').sum()} "
                f"({100 * pmeta.desc.fillna('').astype(str).eq('True').mean():.1f}%).",
                f"Com ao menos uma palavra-chave: {(pd.to_numeric(pmeta.tags, errors='coerce') > 0).sum()}.",
                md(pmeta.lic.fillna("").astype(str).replace("", "(vazia)").value_counts().head(8).to_frame("conjuntos"))]

    # 7. Qualidade das coleções acadêmicas auditadas
    if len(b):
        bo = b[b.status == "ok"]
        q = bo.groupby("colecao").agg(recursos=("status", "size"), instituicoes=("instituicao", "nunique"),
                                      registros_mediana=("total_registros", "median"),
                                      vazias_mediana=("pct_celulas_vazias", "median"),
                                      cobertura_mediana=("cobertura_canonica", "median"))
        out += ["## 7. Coleções acadêmicas auditadas (legíveis)",
                f"Recursos auditados: {len(b)}; legíveis: {len(bo)}.", md(q)]

    # Indicadores por instituição
    por = func[["sigla", "nome", "tipo", "uf", "status_descoberta", "portal_url_melhor"]].set_index("sigla")
    por["conjuntos"] = conj
    por["recursos"] = rec
    por["pct_recursos_formato_aberto"] = (c.groupby("sigla").cat_formato.apply(lambda s: 100 * (s == ABERTO).mean())
                                          .round(1))
    por["conjuntos_mod_12m"] = pm[idade <= 1].reset_index().groupby("sigla").size()
    for cat in ("cursos", "docentes", "discentes"):
        por[f"tem_{cat}"] = [cat in inst_cats.get(s, set()) for s in por.index]
    por.to_csv(f"{a.saida}_instituicoes.csv")

    Path(f"{a.saida}.md").write_text("\n\n".join(map(str, out)) + "\n", encoding="utf-8")
    print("\n\n".join(map(str, out)))


if __name__ == "__main__":
    main()
