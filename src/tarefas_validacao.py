"""Tarefas C (validação da classificação temática) e G (conferência do universo de instituições).

Uso:
    python src/tarefas_validacao.py gerar --rodada resultados/2026-12-01-r2
    python src/tarefas_validacao.py importar --entrada tarefas_C_G_ABC.xlsx
    python src/tarefas_validacao.py avaliar

gerar     sorteia a amostra da tarefa C (semente fixa), grava a classificação automática em
          dados/validacao_gabarito.csv (NÃO vai para a planilha, para não influenciar quem classifica) e
          gera docs/tarefas_C_G.xlsx com as abas de instruções, C e G.
importar  lê a planilha preenchida e grava dados/validacao_tematica.csv e dados/universo_conferencia.csv.
avaliar   compara a classificação humana com a automática e grava resultados/validacao_tematica.md.
"""
import argparse
import csv
import random
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).parent))
from descobrir_portais import categorias  # noqa: E402  (mesma regra usada na coleta)

SEMENTE = 20261201
POR_CATEGORIA = 5   # por categoria acadêmica e por fonte
NAO_ACADEMICOS = 15  # por fonte
ACADEMICAS = ["cursos", "docentes", "discentes", "projetos_pesquisa", "grupos_pesquisa", "monografias",
              "unidades"]
# Na planilha, nomes autoexplicativos; na avaliação, traduzidos para as categorias internas
CATEGORIAS_PLANILHA = {
    "cursos": "cursos",
    "docentes_professores": "docentes",
    "discentes_estudantes": "discentes",
    "projetos_pesquisa_extensao": "projetos_pesquisa",
    "grupos_pesquisa": "grupos_pesquisa",
    "tcc_dissertacoes_teses": "monografias",
    "unidades_academicas": "unidades",
    "outra_academica": "outra_academica",
    "nao_academica": "nao_academica",
}
OPCOES_CATEGORIA = list(CATEGORIAS_PLANILHA)
LEGENDA_CATEGORIAS = [
    ("cursos", "Cursos oferecidos", "cursos de graduação, cursos técnicos, matriz curricular, PPC"),
    ("docentes_professores", "Professores", "docentes ativos, titulação dos professores, servidores com cargo de professor"),
    ("discentes_estudantes", "Estudantes", "alunos matriculados, ingressantes, egressos, concluintes"),
    ("projetos_pesquisa_extensao", "Projetos de pesquisa, extensão ou iniciação científica", "projetos de extensão, bolsistas de IC"),
    ("grupos_pesquisa", "Grupos de pesquisa", "grupos certificados no CNPq"),
    ("tcc_dissertacoes_teses", "Trabalhos acadêmicos de conclusão", "TCCs, monografias, dissertações, teses"),
    ("unidades_academicas", "Unidades acadêmicas", "departamentos, centros, campi, institutos"),
    ("outra_academica", "Outro tema de ensino ou pesquisa", "turmas, estágios, processo seletivo, editais, assistência estudantil"),
    ("nao_academica", "Gestão e assuntos administrativos", "contratos, orçamento, diárias, patrimônio, atas de conselho, servidores técnicos"),
]
DICA_CATEGORIA = ("Assunto principal do conjunto. Veja a aba Categorias. Ex.: dissertações = tcc_dissertacoes_teses; "
                  "atas de conselho = nao_academica; turmas ou estágios = outra_academica.")
DICA_GRANULARIDADE = "individual = uma linha por pessoa, curso ou projeto; agregado = só totais; nao_se_aplica = sem tabela."
GRANULARIDADE = ["individual", "agregado", "nao_se_aplica"]
SIM_NAO = ["sim", "nao"]

GABARITO = Path("dados/validacao_gabarito.csv")
SAIDA_C = Path("dados/validacao_tematica.csv")
SAIDA_G = Path("dados/universo_conferencia.csv")
PLANILHA = Path("docs/tarefas_C_G.xlsx")
ABA_C, ABA_G = "C - Classificação", "G - Instituições"

CAMPOS_C = ["id_amostra", "fonte", "sigla", "titulo", "link"]
PREENCHER_C = ["link_abre", "categoria_principal", "categoria_secundaria", "granularidade", "observacao",
               "verificado_por", "data_verificacao"]
CAMPOS_G = ["sigla", "nome", "tipo", "uf", "situacao", "dominio"]
PREENCHER_G = ["consta_na_lista_oficial", "nome_oficial", "sigla_oficial", "ano_criacao", "lei_criacao",
               "fonte_url", "observacao", "verificado_por", "data_verificacao"]
LISTAS = {
    "link_abre": SIM_NAO, "categoria_principal": OPCOES_CATEGORIA, "categoria_secundaria": OPCOES_CATEGORIA,
    "granularidade": GRANULARIDADE, "consta_na_lista_oficial": SIM_NAO,
}

FONTE = Font(name="Arial", size=10)
NEGRITO = Font(name="Arial", size=10, bold=True)
TITULO = Font(name="Arial", size=14, bold=True)
AMARELO = PatternFill("solid", fgColor="FFF2CC")
CINZA = PatternFill("solid", fgColor="E7E6E6")
CABECALHO = PatternFill("solid", fgColor="D9E1F2")
BORDA = Border(*(Side(style="thin", color="BFBFBF"),) * 4)


# ---------------------------------------------------------------- gerar
def conjuntos_da_rodada(rodada):
    """Um registro por conjunto: fonte, sigla, título, link e categorias automáticas."""
    rod = Path(rodada)
    r = pd.read_csv(rod / "descoberta/resumo.csv")
    func = set(r[r.get("situacao", "em_funcionamento") == "em_funcionamento"].sigla) \
        if "situacao" in r.columns else set(r.sigla)

    c = pd.read_csv(rod / "descoberta/catalogo.csv", low_memory=False)
    c = c[(c.fonte == "ckan") & c.sigla.isin(func)]
    prop = c.groupby(["sigla", "pacote_id"]).agg(
        titulo=("pacote_titulo", "first"), portal=("portal", "first"),
        cats=("categorias_sugeridas", lambda s: sorted(set(";".join(s.fillna("")).split(";")) - {""})),
    ).reset_index()
    prop["fonte"] = "portal_proprio"
    prop["link"] = prop.portal.str.rstrip("/") + "/dataset/" + prop.pacote_id

    g = pd.read_csv(rod / "dados_gov_br/conjuntos.csv")
    g = g[(g.dados_abertos == True) & g.sigla.isin(func)]  # noqa: E712
    gov = pd.DataFrame({
        "sigla": g.sigla, "pacote_id": g.id, "titulo": g.titulo,
        "cats": g.titulo.fillna("").map(lambda t: sorted(categorias(t))),
        "fonte": "dados_gov_br", "link": "https://dados.gov.br/dados/conjuntos-dados/" + g.nome.astype(str),
    })
    return pd.concat([prop[gov.columns], gov], ignore_index=True)


def sortear(todos):
    rng = random.Random(SEMENTE)
    todos = todos.copy()
    todos["estrato"] = todos.cats.map(lambda cs: next((c for c in ACADEMICAS if c in cs), "nao_academico"))
    todos["chave"] = todos.fonte + "|" + todos.sigla + "|" + todos.pacote_id.astype(str)
    amostra = []
    for fonte in ("portal_proprio", "dados_gov_br"):
        for estrato in ACADEMICAS + ["nao_academico"]:
            pop = todos[(todos.fonte == fonte) & (todos.estrato == estrato)].sort_values("chave")
            n = NAO_ACADEMICOS if estrato == "nao_academico" else POR_CATEGORIA
            idx = rng.sample(list(pop.index), min(n, len(pop)))
            sel = todos.loc[idx].copy()
            sel["populacao_estrato"] = len(pop)
            amostra.append(sel)
    am = pd.concat(amostra, ignore_index=True)
    ordem = list(range(len(am)))
    rng.shuffle(ordem)
    am = am.iloc[ordem].reset_index(drop=True)
    am.insert(0, "id_amostra", [f"C{i + 1:03d}" for i in range(len(am))])
    am["categorias_automaticas"] = am.cats.map(";".join)
    return am


def montar_aba(ws, campos, linhas, preencher, larguras):
    ws.append(campos + preencher)
    for c in ws[1]:
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for linha in linhas:
        ws.append([linha.get(k, "") for k in campos] + [""] * len(preencher))
    n = len(linhas) + 1
    todas = campos + preencher
    for row in ws.iter_rows(min_row=2, max_row=n):
        for c in row:
            campo = todas[c.column - 1]
            c.font, c.border = FONTE, BORDA
            c.fill = AMARELO if campo in preencher else CINZA
            c.alignment = Alignment(wrap_text=campo in ("titulo", "nome", "observacao", "link"), vertical="top")
            if campo == "link" and c.value:
                c.hyperlink, c.font = c.value, Font(name="Arial", size=10, color="0563C1", underline="single")
    for j, campo in enumerate(todas, 1):
        ws.column_dimensions[get_column_letter(j)].width = larguras.get(campo, 16)
        if campo in LISTAS:
            dica = {"categoria_principal": DICA_CATEGORIA, "categoria_secundaria": DICA_CATEGORIA,
                    "granularidade": DICA_GRANULARIDADE}.get(campo)
            dv = DataValidation(type="list", formula1='"' + ",".join(LISTAS[campo]) + '"', allow_blank=True,
                                showErrorMessage=True, errorTitle="Valor inválido", error="Escolha um valor da lista.",
                                showInputMessage=bool(dica), promptTitle=campo[:32] if dica else None, prompt=dica)
            ws.add_data_validation(dv)
            dv.add(f"{get_column_letter(j)}2:{get_column_letter(j)}{n + (30 if ws.title == ABA_G else 0)}")
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(todas))}{n}"


INSTRUCOES = [
    ("Tarefas C e G — validação da classificação e conferência das instituições", TITULO),
    ("", None),
    ("O roteiro completo está no guia em Word (guia_tarefas_C_G.docx). Resumo:", FONTE),
    ("• Preencha só as células AMARELAS. As cinza já vêm preenchidas: não altere, não apague colunas nem reordene.", FONTE),
    ("• Nas colunas com seta, escolha o valor na lista. Datas no formato AAAA-MM-DD; em 'verificado_por', suas iniciais.", FONTE),
    ("", None),
    ("Aba C — Classificação (100 conjuntos de dados)", NEGRITO),
    ("Abra o link de cada conjunto e diga de que trata. Decida pelo conteúdo (título, descrição e, se preciso, o arquivo),", FONTE),
    ("não pelo nome do grupo ou da pró-reitoria que publicou. Não pesquise como o conjunto foi classificado antes.", FONTE),
    ("• categoria_principal: o assunto principal. A aba 'Categorias' explica cada opção, com exemplos.", FONTE),
    ("  Ex.: dissertações e teses = 'tcc_dissertacoes_teses'; turmas e estágios = 'outra_academica'; atas = 'nao_academica'.", FONTE),
    ("• categoria_secundaria: só se o conjunto tratar claramente de um segundo assunto; senão, deixe em branco.", FONTE),
    ("• granularidade: 'individual' (uma linha por pessoa, curso ou projeto), 'agregado' (só totais) ou 'nao_se_aplica'.", FONTE),
    ("• link_abre: 'nao' se a página não abrir; nesse caso, preencha só observacao, verificado_por e data.", FONTE),
    ("", None),
    ("Aba G — Instituições (113)", NEGRITO),
    ("Confira cada instituição na lista oficial (e-MEC: https://emec.mec.gov.br; Rede Federal:", FONTE),
    ("https://www.gov.br/mec/pt-br/assuntos/ept/rede-federal) e anote ano e lei de criação.", FONTE),
    ("• Se encontrar na lista oficial uma instituição federal que não está aqui, acrescente uma linha no fim da aba.", FONTE),
    ("", None),
    ("Exemplo de linha preenchida (aba C)", NEGRITO),
]
EXEMPLO = {"id_amostra": "C000", "fonte": "portal_proprio", "sigla": "UFXX", "titulo": "Docentes ativos 2025",
           "link_abre": "sim", "categoria_principal": "docentes_professores", "categoria_secundaria": "",
           "granularidade": "individual", "observacao": "lista com nome, SIAPE, lotação e titulação",
           "verificado_por": "ABC", "data_verificacao": "2026-12-05"}


def gerar(rodada):
    am = sortear(conjuntos_da_rodada(rodada))
    am[["id_amostra", "fonte", "sigla", "pacote_id", "titulo", "link", "estrato", "populacao_estrato",
        "categorias_automaticas"]].to_csv(GABARITO, index=False)
    u = list(csv.DictReader(open("dados/universo.csv", encoding="utf-8")))

    wb = Workbook()
    ins = wb.active
    ins.title = "Instruções"
    for texto, fonte in INSTRUCOES:
        ins.append([texto])
        if fonte:
            ins.cell(ins.max_row, 1).font = fonte
    ins.append(list(EXEMPLO))
    for c in ins[ins.max_row]:
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
    ins.append(list(EXEMPLO.values()))
    for c in ins[ins.max_row]:
        c.font, c.fill, c.border = FONTE, AMARELO, BORDA
    for j in range(1, len(EXEMPLO) + 1):
        ins.column_dimensions[get_column_letter(j)].width = 18

    leg = wb.create_sheet("Categorias")
    leg.append(["valor na planilha", "o que é", "exemplos"])
    for c in leg[1]:
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
    for linha in LEGENDA_CATEGORIAS:
        leg.append(list(linha))
        for c in leg[leg.max_row]:
            c.font, c.border = FONTE, BORDA
            c.alignment = Alignment(wrap_text=True, vertical="top")
    leg.append([])
    leg.append(["Granularidade", "individual = uma linha por pessoa, curso ou projeto; agregado = só totais; "
                "nao_se_aplica = conjuntos não acadêmicos ou sem tabela", ""])
    leg.cell(leg.max_row, 1).font = NEGRITO
    for col, w in zip("ABC", (28, 48, 70)):
        leg.column_dimensions[col].width = w
    montar_aba(wb.create_sheet(ABA_C), CAMPOS_C, am.to_dict("records"), PREENCHER_C,
               {"titulo": 45, "link": 40, "observacao": 40, "categoria_principal": 20, "categoria_secundaria": 20})
    montar_aba(wb.create_sheet(ABA_G), CAMPOS_G, u, PREENCHER_G,
               {"nome": 40, "nome_oficial": 34, "fonte_url": 34, "observacao": 40, "lei_criacao": 20})
    wb.save(PLANILHA)
    print(f"{PLANILHA}: {len(am)} conjuntos na aba C, {len(u)} instituições na aba G; gabarito em {GABARITO}")
    print(am.groupby(["fonte", "estrato"]).size().unstack(0).to_string())


# ---------------------------------------------------------------- importar
def importar(entrada):
    wb = load_workbook(entrada, data_only=True)
    for aba, destino, campos in ((ABA_C, SAIDA_C, CAMPOS_C + PREENCHER_C), (ABA_G, SAIDA_G, CAMPOS_G + PREENCHER_G)):
        linhas = [["" if v is None else str(v).strip() for v in row] for row in wb[aba].iter_rows(values_only=True)]
        if linhas[0][:len(campos)] != campos:
            sys.exit(f"As colunas da aba '{aba}' foram alteradas; não importado.")
        dados = [l[:len(campos)] for l in linhas[1:] if any(l)]
        invalidos = [(i + 2, c, l[j]) for i, l in enumerate(dados) for j, c in enumerate(campos)
                     if c in LISTAS and l[j] and l[j] not in LISTAS[c]]
        if invalidos:
            sys.exit(f"Valores fora da lista na aba '{aba}' (linha, coluna, valor): {invalidos[:10]}")
        with open(destino, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(campos)
            w.writerows(dados)
        print(f"{destino}: {len(dados)} linhas")


# ---------------------------------------------------------------- avaliar
def avaliar():
    gab = pd.read_csv(GABARITO)
    hum = pd.read_csv(SAIDA_C, dtype=str).fillna("")
    d = gab.merge(hum[["id_amostra", "link_abre", "categoria_principal", "categoria_secundaria", "granularidade"]],
                  on="id_amostra")
    d = d[(d.link_abre == "sim") & (d.categoria_principal != "")].copy()
    d["auto"] = d.categorias_automaticas.fillna("").map(lambda s: set(s.split(";")) - {""})
    d["humano"] = d.apply(lambda r: {CATEGORIAS_PLANILHA.get(r.categoria_principal, r.categoria_principal),
                                     CATEGORIAS_PLANILHA.get(r.categoria_secundaria, r.categoria_secundaria)} - {""},
                          axis=1)
    d["auto_acad"] = d.auto.map(bool)
    d["hum_acad"] = d.humano.map(lambda h: bool(h - {"nao_academica"}))
    # peso de cada conjunto: população do estrato / tamanho da amostra do estrato
    tam = d.groupby(["fonte", "estrato"]).id_amostra.transform("count")
    d["peso"] = d.populacao_estrato / tam

    out = [f"# Validação da classificação temática ({len(d)} conjuntos classificados)", ""]
    # precisão por categoria: entre os que a regra pôs na categoria, quantos o humano também pôs
    linhas = []
    for c in ACADEMICAS:
        sub = d[d.estrato == c]
        if len(sub):
            linhas.append({"categoria": c, "n": len(sub),
                           "precisao_%": round(100 * sub.humano.map(lambda h: c in h).mean(), 1),
                           "academico_para_o_humano_%": round(100 * sub.hum_acad.mean(), 1)})
    out += ["## Precisão da regra por categoria", pd.DataFrame(linhas).to_markdown(index=False), ""]
    nao = d[d.estrato == "nao_academico"]
    if len(nao):
        out += [f"Entre os {len(nao)} conjuntos que a regra considerou não acadêmicos, o humano considerou "
                f"acadêmicos {100 * nao.hum_acad.mean():.1f}% (conjuntos acadêmicos que a regra deixa escapar).", ""]
    # estimativas ponderadas para o universo
    for fonte, sub in d.groupby("fonte"):
        w = sub.peso
        est_auto = (w * sub.auto_acad).sum() / w.sum()
        est_hum = (w * sub.hum_acad).sum() / w.sum()
        po = (w * (sub.auto_acad == sub.hum_acad)).sum() / w.sum()
        pa, ph = est_auto, est_hum
        pe = pa * ph + (1 - pa) * (1 - ph)
        kappa = (po - pe) / (1 - pe) if pe < 1 else float("nan")
        out += [f"## {fonte}",
                f"Escopo acadêmico estimado: regra {100 * est_auto:.1f}%; humano {100 * est_hum:.1f}%.",
                f"Concordância (ponderada): {100 * po:.1f}%; kappa de Cohen: {kappa:.2f}.", ""]
    gr = d[d.hum_acad].granularidade.value_counts()
    out += ["## Granularidade dos conjuntos acadêmicos (segundo o humano)", gr.to_frame("conjuntos").to_markdown(), ""]
    Path("resultados/validacao_tematica.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gerar")
    g.add_argument("--rodada", required=True)
    i = sub.add_parser("importar")
    i.add_argument("--entrada", required=True)
    sub.add_parser("avaliar")
    a = ap.parse_args()
    {"gerar": lambda: gerar(a.rodada), "importar": lambda: importar(a.entrada), "avaliar": avaliar}[a.cmd]()


if __name__ == "__main__":
    main()
