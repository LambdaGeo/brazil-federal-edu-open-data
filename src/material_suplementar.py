"""Material suplementar do artigo: tabelas pedidas na avaliação por pares.

Gera, a partir da rodada consolidada e dos arquivos de dados/, tabelas que documentam o universo, a seleção dos
recursos auditados, a amostra de validação, as rodadas, a sobreposição de títulos, os formatos, a coorte de 2023
e as concentrações citadas no resumo.

Uso:
    python src/material_suplementar.py --rodada resultados/consolidado --referencia 2026-12-03
Saída: <rodada>/suplementar/ (material_suplementar.md e um CSV por tabela).
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from diagnostico import categoria_formato, md, normaliza_formato  # noqa: E402
from numeros_artigo import licenca_cat  # noqa: E402
from tarefas_validacao import CATEGORIAS_PLANILHA  # noqa: E402

COM_DADOS = {"ckan", "pagina_com_links"}
RODADAS = ["2026-12-01", "2026-12-01-r2", "2026-12-02", "2026-12-03"]


def norm_titulo(t):
    t = "".join(ch for ch in unicodedata.normalize("NFKD", str(t)) if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def grava(pasta, nome, df, out, titulo, nota=""):
    df.to_csv(pasta / f"{nome}.csv", index=False)
    out += [f"## {titulo}", ""] + ([nota, ""] if nota else []) + [md(df.set_index(df.columns[0])), ""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodada", default="resultados/consolidado")
    ap.add_argument("--referencia", default="2026-12-03")
    a = ap.parse_args()
    rod = Path(a.rodada)
    pasta = rod / "suplementar"
    pasta.mkdir(exist_ok=True)
    out = ["# Material suplementar", "",
           f"Gerado por `src/material_suplementar.py` a partir de `{rod}` e de `dados/`.", ""]

    # ---------------------------------------------------------------- S1. Universo
    u = pd.read_csv("dados/universo.csv")
    conf = pd.read_csv("resultados/conferencia_universo/conferencia.csv")
    no_emec = set(conf.loc[conf.situacao == "nos_dois", "sigla_universo"].dropna())
    u["consta_no_emec"] = u.sigla.isin(no_emec).map({True: "sim", False: "não"})
    u["incluida"] = (u.situacao == "em_funcionamento").map({True: "sim", False: "não"})
    u["motivo"] = u.apply(lambda r: "registro ativo no e-MEC e em funcionamento" if r.incluida == "sim"
                          else "criada em 2026, em implantação, sem endereço na web nem registro no e-MEC", axis=1)
    s1 = u[["sigla", "nome", "tipo", "uf", "incluida", "consta_no_emec", "motivo", "observacao"]].fillna("")
    grava(pasta, "S1_universo", s1, out, "S1. Universo: 113 instituições consideradas e 110 incluídas",
          "Critério: instituições federais de ensino vinculadas ao MEC (universidades, incluída a UTFPR, e institutos "
          "federais) com registro ativo no cadastro e-MEC em dezembro de 2026. Fora do universo por definição: o "
          "Colégio Pedro II (educação básica como atividade principal), que consta do e-MEC. "
          f"Incluídas: {int((u.incluida == 'sim').sum())} "
          f"({int(((u.incluida == 'sim') & (u.tipo == 'Universidade')).sum())} universidades e "
          f"{int(((u.incluida == 'sim') & (u.tipo == 'Instituto')).sum())} institutos).")

    # ---------------------------------------------------------------- S2. Manifesto dos recursos auditados
    au = pd.read_csv(rod / "auditoria_novas_consolidado.csv")
    s2 = au[["instituicao", "colecao", "url_alvo", "rodada_usada", "status", "formato", "total_registros",
             "n_colunas", "pct_celulas_vazias", "campos_canonicos_achados", "campos_canonicos_total"]].copy()
    s2["instituicao"] = s2.instituicao.str.upper()
    s2 = s2.sort_values(["instituicao", "colecao"])
    largas = au[au.n_colunas > 40]
    grava(pasta, "S2_manifesto_recursos_auditados", s2, out,
          f"S2. Manifesto dos {len(au)} recursos auditados (um por instituição e coleção)",
          "Regra de escolha (src/descobrir_portais.py, função escolher): entre os recursos do portal próprio cujo "
          "título do conjunto ou do recurso contém termos da coleção e que podem ser lidos (CKAN com base de "
          "consulta ativa ou arquivo CSV, JSON, XLS/XLSX ou ODS), prefere-se o que está na base de consulta do CKAN, "
          "depois o de formato legível e, por fim, o modificado mais recentemente. Na consolidação, usa-se o "
          "resultado 'ok' mais recente entre as rodadas; sem nenhum, o mais recente. Leitura: até 1.000 linhas "
          "(as primeiras do arquivo ou da consulta) para células vazias; nomes de todas as colunas para o "
          "reconhecimento dos atributos; separador e codificação detectados automaticamente (UTF-8 e depois "
          "Latin-1); vazio = célula nula ou só com espaços. "
          f"Status: {au.status.value_counts().to_dict()}. Recursos legíveis com mais de 40 colunas: {len(largas)} "
          f"({', '.join(f'{i.upper()} {c} ({int(n)})' for i, c, n in zip(largas.instituicao, largas.colecao, largas.n_colunas))}).")

    # ---------------------------------------------------------------- S3. Amostra de validação por fonte e estrato
    gab = pd.read_csv("dados/validacao_gabarito.csv")
    ref = pd.read_csv("dados/validacao_tematica_Andre.csv", dtype=str).fillna("")
    d = gab.merge(ref[["id_amostra", "link_abre", "categoria"]], on="id_amostra")
    d["valido"] = (d.link_abre == "sim") & (d.categoria != "")
    v = d[d.valido]
    s3 = (d.groupby(["fonte", "estrato"]).agg(populacao=("populacao_estrato", "first"), sorteados=("id_amostra", "size"),
                                              validos=("valido", "sum")).reset_index())
    s3["peso"] = (s3.populacao / s3.validos).round(1)
    s3.insert(0, "fonte_estrato", s3.fonte + " / " + s3.estrato)
    s3 = s3.drop(columns=["fonte", "estrato"])
    grava(pasta, "S3_estratos_validacao", s3, out, "S3. Amostra de validação por fonte e estrato",
          "população = conjuntos da fonte que a regra pôs no estrato; peso = população / válidos (os pesos são "
          "recalculados com os válidos, de modo que as perdas por página inacessível são redistribuídas dentro do "
          "estrato). Bootstrap: 2.000 réplicas; em cada uma, os conjuntos válidos são reamostrados com reposição "
          "dentro de cada estrato, separadamente por fonte (semente 20261201). Cada conjunto da amostra pertence a "
          "uma só fonte.")
    mats = []
    for fonte, sub in v.groupby("fonte"):
        regra = sub.estrato.ne("nao_academico").map({True: "acadêmico", False: "não acadêmico"})
        hum = sub.categoria.ne("nao_academica").map({True: "acadêmico", False: "não acadêmico"})
        m = pd.crosstab(regra, hum).reindex(index=["acadêmico", "não acadêmico"],
                                            columns=["acadêmico", "não acadêmico"], fill_value=0)
        for r_, row in m.iterrows():
            mats.append({"fonte_regra": f"{fonte} / regra: {r_}", "humano_academico": int(row["acadêmico"]),
                         "humano_nao_academico": int(row["não acadêmico"])})
    grava(pasta, "S3b_matriz_confusao", pd.DataFrame(mats), out,
          "S3b. Matriz de confusão (contagens não ponderadas): regra × avaliador de referência")
    conf_cat = pd.crosstab(v.estrato, v.categoria.map(lambda c: CATEGORIAS_PLANILHA.get(c, c)))
    conf_cat.to_csv(pasta / "S3c_matriz_colecoes.csv")
    out += ["## S3c. Coleção pela regra (linhas) × coleção pelo avaliador de referência (colunas)", "",
            md(conf_cat), ""]

    # ---------------------------------------------------------------- S4. Fluxo das classificações humanas
    linhas = []
    for nome, arq in (("Avaliador 1 (referência)", "dados/validacao_tematica_Andre.csv"),
                      ("Avaliador 2", "dados/validacao_tematica_Suelen.csv"),
                      ("Avaliadora 3 (parcial)", "dados/validacao_tematica_JLC.csv")):
        t = pd.read_csv(arq, dtype=str).fillna("")
        feitos = t[(t.link_abre != "") | (t.categoria != "")]
        linhas.append({"avaliador": nome, "linhas_classificadas": len(feitos),
                       "pagina_nao_abriu": int((feitos.link_abre == "nao").sum()),
                       "sem_categoria_ou_excluida": int(((feitos.link_abre == "sim") & (feitos.categoria == "")).sum()),
                       "validos": int(((feitos.link_abre == "sim") & (feitos.categoria != "")).sum())})
    grava(pasta, "S4_fluxo_classificacoes", pd.DataFrame(linhas), out, "S4. Fluxo das classificações humanas",
          "No avaliador 2, 8 respostas 'Ata' foram atribuídas a não acadêmica (regra expressa do guia) e 8 respostas "
          "em texto livre sem correspondência foram excluídas (dados/planilhas_validacao/LEIAME.md). A referência "
          "foi definida como o avaliador com a planilha completa e sem respostas fora do vocabulário. Conjuntos em "
          "comum: avaliadores 1 e 2, 85; 1 e 3, 38; 2 e 3, 30 (resultados/validacao_tematica.md).")

    # ---------------------------------------------------------------- S5. Rodadas
    ip = pd.read_csv(rod / "instabilidade_portais.csv")
    linhas = []
    for col in RODADAS + ["status_consolidado"]:
        linhas.append({"rodada": col, "com_portal_com_dados": int(ip[col].isin(COM_DADOS).sum()),
                       "ckan": int((ip[col] == "ckan").sum()), "pagina_com_links": int((ip[col] == "pagina_com_links").sum()),
                       "pagina_sem_links": int((ip[col] == "pagina_sem_links").sum()),
                       "nao_localizado": int((ip[col] == "nao_localizado").sum())})
    sem1 = ip[RODADAS[1:]].isin(COM_DADOS).any(axis=1)
    linhas.append({"rodada": "consolidado sem a 1ª rodada", "com_portal_com_dados": int(sem1.sum()),
                   "ckan": None, "pagina_com_links": None, "pagina_sem_links": None, "nao_localizado": None})
    cat_r = []
    for r_ in RODADAS:
        p = Path("resultados") / r_ / "descoberta/catalogo.csv"
        if p.exists():
            cc = pd.read_csv(p, low_memory=False)
            cat_r.append({"rodada": r_, "conjuntos_ckan": cc[cc.fonte == "ckan"].drop_duplicates(["sigla", "pacote_id"]).shape[0],
                          "recursos": len(cc), "tem_grupos": "grupos" in cc.columns and cc.grupos.notna().any()})
    s5 = pd.DataFrame(linhas)
    grava(pasta, "S5_rodadas", s5, out, "S5. Portais próprios com dados por rodada",
          "Consolidação: para cada instituição, o melhor status observado entre 1º e 3 de dezembro de 2026 "
          "(disponibilidade observada na janela, não retrato de um instante). A 1ª rodada usou a versão anterior do "
          "instrumento, que não registrava os grupos CKAN; as demais rotinas (descoberta, catalogação, auditoria) "
          "não mudaram entre as versões.")
    grava(pasta, "S5b_catalogo_por_rodada", pd.DataFrame(cat_r), out, "S5b. Tamanho do catálogo por rodada")

    # ---------------------------------------------------------------- S6. Sobreposição de títulos
    c = pd.read_csv(rod / "descoberta/catalogo.csv", low_memory=False)
    r = pd.read_csv(rod / "descoberta/resumo.csv")
    func = set(r.loc[r.situacao == "em_funcionamento", "sigla"])
    pac = c[(c.fonte == "ckan") & c.sigla.isin(func)].drop_duplicates(["sigla", "pacote_id"])
    cg = pd.read_csv(rod / "dados_gov_br/conjuntos.csv")
    cg = cg[cg.sigla.isin(func) & (cg.dados_abertos == True)]  # noqa: E712
    pac = pac.assign(t=pac.pacote_titulo.map(norm_titulo))
    cg = cg.assign(t=cg.titulo.map(norm_titulo))
    ambos = set(pac.sigla) & set(cg.sigla)
    linhas = []
    for s_ in sorted(ambos):
        tp = pac[pac.sigla == s_].t.value_counts()
        tg = cg[cg.sigla == s_].t
        ug = set(tg)
        iguais = ug & set(tp.index)
        linhas.append({"sigla": s_, "titulos_dados_gov_br": len(ug), "titulo_igual_no_portal": len(iguais),
                       "pct": round(100 * len(iguais) / len(ug), 1),
                       "conjuntos_dados_gov_br": len(tg),
                       "titulos_com_mais_de_um_conjunto_no_portal": int(sum(tp[t] > 1 for t in iguais)),
                       "titulos_com_mais_de_um_conjunto_no_federal": int((tg.value_counts() > 1).sum())})
    s6 = pd.DataFrame(linhas).sort_values("pct")
    grava(pasta, "S6_sobreposicao_titulos", s6, out, "S6. Sobreposição de títulos entre portal próprio e dados.gov.br",
          "Correspondência por título normalizado (sem acentos, minúsculas, pontuação e espaços reduzidos a um "
          "espaço), dentro da mesma instituição e contada sobre títulos distintos. As duas últimas colunas mostram "
          "títulos que correspondem a mais de um conjunto em cada fonte (multiplicidade). É uma estimativa de sobreposição nominal: títulos "
          f"iguais podem designar conteúdos diferentes e títulos diferentes, o mesmo conteúdo. Total: "
          f"{int(s6.titulo_igual_no_portal.sum())} de {int(s6.titulos_dados_gov_br.sum())} títulos federais "
          f"({100 * s6.titulo_igual_no_portal.sum() / s6.titulos_dados_gov_br.sum():.1f}%); "
          f"conjuntos distintos estimados: {len(pac) + len(cg) - int(s6.titulo_igual_no_portal.sum())}.")

    # ---------------------------------------------------------------- S7. Formatos
    cf = c[c.sigla.isin(func)].copy()
    cf["grafia"] = cf.formato.fillna("").astype(str).str.strip()
    cf["formato_normalizado"] = cf.formato.map(normaliza_formato)
    cf["categoria"] = cf.formato_normalizado.map(categoria_formato)
    s7 = (cf.groupby(["grafia", "formato_normalizado", "categoria"]).size().rename("recursos").reset_index()
          .sort_values(["categoria", "formato_normalizado", "recursos"], ascending=[True, True, False]))
    s7["grafia"] = s7.grafia.replace("", "(vazio)")
    grava(pasta, "S7_formatos", s7, out, "S7. Grafias do campo de formato, formato normalizado e categoria",
          f"{s7[s7.grafia != '(vazio)'].grafia.str.lower().nunique()} grafias distintas (sem distinguir maiúsculas) "
          f"para {s7[s7.formato_normalizado != ''].formato_normalizado.nunique()} formatos. A categoria vem do "
          "metadado de formato declarado no catálogo, não da inspeção do conteúdo: é uma classificação operacional. "
          "Aberto e estruturado: csv, json, xml, ods, geojson, tsv, zip+csv, api, parquet, rdf, ttl, jsonld; "
          "planilha proprietária: xls, xlsx, xlsm; não estruturado: os demais formatos declarados (pdf, doc, docx, "
          "odt, txt, html, zip etc.).")

    # ---------------------------------------------------------------- S8. Coorte de 2023
    aud = [x for x in sorted(rod.glob("auditoria_*.csv")) if "novas" not in x.name]
    a23 = pd.read_csv(aud[0])
    st = a23.status.astype(str)
    inconc = st.str.startswith(("erro_conexao", "timeout"))
    ok = st.isin(["ok", "ok_parcial"])
    s8 = pd.DataFrame([
        {"situacao": "acessível no mesmo endereço", "recursos": int(ok.sum())},
        {"situacao": "falha de acesso observada", "recursos": int((~ok & ~inconc).sum())},
        {"situacao": "inconclusivo (conexão ou tempo esgotado)", "recursos": int(inconc.sum())},
    ])
    s8["pct_de_todos"] = (100 * s8.recursos / len(a23)).round(1)
    concl = s8.recursos[:2].sum()
    s8["pct_dos_conclusivos"] = [round(100 * x / concl, 1) for x in s8.recursos[:2]] + [None]
    det = st[~ok & ~inconc].value_counts().to_dict()
    grava(pasta, "S8_coorte_2023", s8, out, f"S8. Coorte de 2023: {len(a23)} recursos usados pela iniciativa de integração",
          f"População-alvo: os {len(a23)} recursos consumidos em 2023 (não todos os recursos então publicados). "
          f"Falhas observadas por código: {det}. Erros de servidor e acesso negado não comprovam remoção.")

    # ---------------------------------------------------------------- S9. Concentrações
    pac2 = pac.assign(lic=pac.licenca.map(licenca_cat))
    refd = pd.Timestamp(a.referencia, tz="UTC")
    pac2["velho"] = (refd - pd.to_datetime(pac2.pacote_modificado, errors="coerce", utc=True)).dt.days / 365.25 > 3
    linhas = []
    for nome, cond in (("sem licença", pac2.lic == "não especificada ou ausente"),
                       ("sem modificação há mais de 3 anos", pac2.velho)):
        cont = pac2[cond].groupby("sigla").size().sort_values(ascending=False)
        tot = pac2.groupby("sigla").size()
        for i, (s_, n) in enumerate(cont.head(3).items(), 1):
            linhas.append({"indicador_posicao": f"{nome} — {i}º", "portal": s_, "conjuntos_na_situacao": int(n),
                           "conjuntos_do_portal": int(tot[s_]), "pct_do_total_na_situacao": round(100 * n / cond.sum(), 1)})
        linhas.append({"indicador_posicao": f"{nome} — 3 maiores", "portal": "", "conjuntos_na_situacao": int(cont.head(3).sum()),
                       "conjuntos_do_portal": None, "pct_do_total_na_situacao": round(100 * cont.head(3).sum() / cond.sum(), 1)})
        linhas.append({"indicador_posicao": f"{nome} — total", "portal": "", "conjuntos_na_situacao": int(cond.sum()),
                       "conjuntos_do_portal": len(pac2), "pct_do_total_na_situacao": 100.0})
    grava(pasta, "S9_concentracoes", pd.DataFrame(linhas), out, "S9. Concentração da falta de licença e da ausência de modificação",
          f"Conjuntos dos {pac2.sigla.nunique()} portais CKAN; data de referência {a.referencia}.")

    (pasta / "material_suplementar.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(l for l in out if not l.startswith("|")))


if __name__ == "__main__":
    main()
