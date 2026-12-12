"""Tarefas C (validação da classificação temática) e G (conferência do universo de instituições).

Uso:
    python src/tarefas_validacao.py gerar --rodada resultados/2026-12-01-r2
    python src/tarefas_validacao.py planilha        # só remonta a planilha em branco, com a mesma amostra
    python src/tarefas_validacao.py importar --entrada tarefa_validacao_ABC.xlsx --avaliador ABC
    python src/tarefas_validacao.py importar --entrada tarefa_validacao_XYZ.xlsx --avaliador XYZ
    python src/tarefas_validacao.py avaliar
    python src/tarefas_validacao.py avaliar --referencia ABC   # ABC é a referência; os demais, só concordância

Uma ou mais pessoas: importe a planilha de cada uma com --avaliador. Se dividiram as linhas, as partes são
juntadas. Se classificaram as mesmas linhas, avaliar calcula a concordância entre elas (kappa) e grava as
divergências em dados/validacao_divergencias.xlsx; na reunião de consenso, preencha as colunas amarelas desse
arquivo e rode avaliar de novo: o consenso passa a ser a referência.

gerar     sorteia a amostra da tarefa C (semente fixa), grava a classificação automática em
          dados/validacao_gabarito.csv (NÃO vai para a planilha, para não influenciar quem classifica) e
          gera docs/tarefa_validacao.xlsx (instruções, categorias com exemplos e classificação).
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
EXEMPLOS_RESOLVIDOS = [
    ("Docentes ativos 2025", "docentes_professores", "lista_de_registros (uma linha por professor)"),
    ("Quantitativo de docentes por campus", "docentes_professores", "so_totais (só a quantidade, sem a lista)"),
    ("Servidores por cargo (docentes e técnicos)", "docentes_professores",
     "lista_de_registros; anotar 'inclui técnicos' (só se der para separar os professores pelo cargo)"),
    ("Relação de técnicos-administrativos", "nao_academica", "lista_de_registros"),
    ("Quantitativo de alunos por curso", "discentes_estudantes", "so_totais"),
    ("Estudantes matriculados 2025.1", "discentes_estudantes", "lista_de_registros"),
    ("Cursos de graduação ofertados", "cursos", "lista_de_registros (uma linha por curso)"),
    ("Dissertações e teses defendidas", "tcc_dissertacoes_teses", "lista_de_registros"),
    ("Projetos de extensão aprovados", "projetos_pesquisa_extensao", "lista_de_registros"),
    ("Bolsistas de iniciação científica", "projetos_pesquisa_extensao", "lista_de_registros"),
    ("Grupos de pesquisa certificados", "grupos_pesquisa", "lista_de_registros"),
    ("Departamentos e centros acadêmicos", "unidades_academicas", "lista_de_registros"),
    ("Turmas ofertadas no semestre", "outra_academica", "lista_de_registros"),
    ("Editais de iniciação científica", "outra_academica", "documento_ou_texto (são editais, não projetos)"),
    ("Taxa de evasão por curso", "discentes_estudantes", "so_totais"),
    ("Ata da sessão do CONSEPE nº 700", "nao_academica", "documento_ou_texto (ata de conselho, mesmo que cite cursos)"),
    ("Contratos vigentes; diárias e passagens", "nao_academica", "lista_de_registros"),
    ("Relatório de gestão da pró-reitoria de graduação", "nao_academica", "documento_ou_texto (é sobre a gestão)"),
]
# "O que o conjunto traz": pergunta simples, respondida em todas as linhas; vira a granularidade na avaliação
O_QUE_TRAZ = {"lista_de_registros": "individual", "so_totais": "agregado", "documento_ou_texto": "nao_se_aplica"}
SIM_NAO = ["sim", "nao"]

GABARITO = Path("dados/validacao_gabarito.csv")
SAIDA_C = Path("dados/validacao_tematica.csv")
SAIDA_G = Path("dados/universo_conferencia.csv")
PLANILHA = Path("docs/tarefa_validacao.xlsx")
ABA_C, ABA_G = "Classificação", "G - Instituições"
ABAS_C_ANTIGAS = ("C - Classificação",)  # planilhas da versão anterior (tarefas C e G)

CAMPOS_C = ["id_amostra", "fonte", "sigla", "titulo", "link"]
PREENCHER_C = ["link_abre", "categoria", "o_que_traz", "observacao",
               "verificado_por", "data_verificacao"]
CAMPOS_G = ["sigla", "nome", "tipo", "uf", "situacao", "dominio"]
PREENCHER_G = ["consta_na_lista_oficial", "nome_oficial", "sigla_oficial", "ano_criacao", "lei_criacao",
               "fonte_url", "observacao", "verificado_por", "data_verificacao"]
LISTAS = {
    "link_abre": SIM_NAO, "categoria": OPCOES_CATEGORIA, "o_que_traz": list(O_QUE_TRAZ),
    "consta_na_lista_oficial": SIM_NAO,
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
            # opções numa aba oculta, referidas por intervalo e sem mensagem de entrada: a lista escrita na própria
            # regra, com mensagem, se perdia ao abrir a planilha no Google Planilhas
            lst = ws.parent["Listas"] if "Listas" in ws.parent.sheetnames else ws.parent.create_sheet("Listas")
            lst.sheet_state = "hidden"
            col = get_column_letter(list(LISTAS).index(campo) + 1)
            for k, v in enumerate(LISTAS[campo], 1):
                lst[f"{col}{k}"] = v
            dv = DataValidation(type="list", formula1=f"Listas!${col}$1:${col}${len(LISTAS[campo])}",
                                allow_blank=True, showErrorMessage=True, errorTitle="Valor inválido",
                                error="Escolha um valor da lista.")
            ws.add_data_validation(dv)
            dv.add(f"{get_column_letter(j)}2:{get_column_letter(j)}{n + (30 if ws.title == ABA_G else 0)}")
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(todas))}{n}"


INSTRUCOES = [
    ("Tarefa de validação — classificação temática de conjuntos de dados abertos", TITULO),
    ("", None),
    ("Para que serve: medir se a classificação automática dos conjuntos de dados (por palavras no título) está certa.", FONTE),
    ("A sua classificação, feita com calma, é a referência. O roteiro completo, com exemplos, está no guia em Word.", FONTE),
    ("", None),
    ("Como preencher (aba Classificação, 100 linhas)", NEGRITO),
    ("1. Clique no link de cada linha e abra a página do conjunto de dados.", FONTE),
    ("2. link_abre: 'sim' ou 'nao'. Se não abrir, tente de novo mais tarde; se continuar, marque 'nao' e siga em frente.", FONTE),
    ("3. categoria: escolha UMA das nove opções da lista (seta na célula). Não escreva o assunto com suas palavras", FONTE),
    ("   (por exemplo, 'Ata' ou 'Servidores'): encaixe o conjunto na opção mais próxima. A aba Categorias explica", FONTE),
    ("   cada opção e traz exemplos resolvidos; leia-a antes de começar.", FONTE),
    ("4. o_que_traz: o conjunto traz uma LISTA (uma linha por pessoa, curso ou projeto), SÓ TOTAIS (quantidades,", FONTE),
    ("   como 'número de docentes por campus') ou é um DOCUMENTO (ata, relatório, edital)? Responda em todas as linhas,", FONTE),
    ("   mesmo quando o arquivo não abrir: decida pelo título e pela descrição e anote a dúvida em observacao.", FONTE),
    ("5. observacao: o que ajudar a entender a decisão. Depois, suas iniciais em verificado_por e a data no formato", FONTE),
    ("   AAAA-MM-DD (por exemplo, 2026-12-10), em todas as linhas feitas.", FONTE),
    ("", None),
    ("Em dupla: cada pessoa preenche a SUA cópia, sozinha, sem combinar respostas. As divergências são resolvidas", FONTE),
    ("depois, numa reunião de consenso. Dúvidas durante o trabalho: consulte o guia ou o professor, não o colega.", FONTE),
    ("", None),
    ("Regras importantes", NEGRITO),
    ("• Preencha só as células AMARELAS; nas colunas com seta, escolha um valor da lista.", FONTE),
    ("• Decida pelo CONTEÚDO (título, descrição, arquivos), não pelo grupo ou pela pró-reitoria que publicou.", FONTE),
    ("• Não procure saber como o conjunto foi classificado automaticamente: isso invalidaria a validação.", FONTE),
    ("• Na dúvida, escolha a opção mais próxima e explique em observacao.", FONTE),
    ("", None),
    ("Programa e entrega", NEGRITO),
    ("• Prefira Excel ou LibreOffice no computador. No Google Planilhas, confira se as colunas link_abre, categoria e", FONTE),
    ("  o_que_traz mostram a seta da lista; se não mostrarem, avise o professor antes de continuar.", FONTE),
    ("• Devolva o arquivo em .xlsx (não em .csv), com o seu nome no arquivo.", FONTE),
    ("", None),
    ("Exemplo de linha preenchida", NEGRITO),
]
EXEMPLO = {"id_amostra": "C000", "fonte": "portal_proprio", "sigla": "UFXX", "titulo": "Docentes ativos 2025",
           "link_abre": "sim", "categoria": "docentes_professores", "o_que_traz": "lista_de_registros",
           "observacao": "lista com nome, SIAPE, lotação e titulação",
           "verificado_por": "ABC", "data_verificacao": "2026-12-05"}


def gerar(rodada):
    am = sortear(conjuntos_da_rodada(rodada))
    am[["id_amostra", "fonte", "sigla", "pacote_id", "titulo", "link", "estrato", "populacao_estrato",
        "categorias_automaticas"]].to_csv(GABARITO, index=False)
    montar_planilha(am)
    print(am.groupby(["fonte", "estrato"]).size().unstack(0).to_string())


def planilha():
    """Remonta a planilha em branco a partir da amostra já sorteada (sem sortear de novo)."""
    am = pd.read_csv(GABARITO, dtype=str).fillna("")
    montar_planilha(am)


def montar_planilha(am):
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
    leg.append(["O que o conjunto traz (coluna o_que_traz)", "", ""])
    leg.cell(leg.max_row, 1).font = NEGRITO
    for linha in (("lista_de_registros", "Uma linha por pessoa, curso, projeto ou trabalho",
                   "lista de docentes com nome e cargo; cursos com código e turno"),
                  ("so_totais", "Só quantidades, contagens ou percentuais, sem os registros",
                   "número de docentes por campus; alunos por curso; taxa de evasão"),
                  ("documento_ou_texto", "Não é uma tabela de dados", "ata, relatório, edital, plano, portaria")):
        leg.append(list(linha))
        for c in leg[leg.max_row]:
            c.font, c.border = FONTE, BORDA
            c.alignment = Alignment(wrap_text=True, vertical="top")
    leg.append([])
    leg.append(["Exemplos resolvidos", "", ""])
    leg.cell(leg.max_row, 1).font = NEGRITO
    leg.append(["título do conjunto (exemplo)", "categoria", "o_que_traz / observação"])
    for c in leg[leg.max_row]:
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
    for ex in EXEMPLOS_RESOLVIDOS:
        leg.append(list(ex))
        for c in leg[leg.max_row]:
            c.font, c.border = FONTE, BORDA
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in zip("ABC", (28, 48, 70)):
        leg.column_dimensions[col].width = w
    montar_aba(wb.create_sheet(ABA_C), CAMPOS_C, am.to_dict("records"), PREENCHER_C,
               {"titulo": 45, "link": 40, "observacao": 40, "categoria": 26, "o_que_traz": 20})
    wb.save(PLANILHA)
    print(f"{PLANILHA}: {len(am)} conjuntos; gabarito em {GABARITO}")


# ---------------------------------------------------------------- importar
def importar(entrada, avaliador=None):
    wb = load_workbook(entrada, data_only=True)
    aba_c = next((a for a in (ABA_C, *ABAS_C_ANTIGAS) if a in wb.sheetnames), None)
    if not aba_c:
        sys.exit(f"Aba de classificação não encontrada; abas: {wb.sheetnames}")
    saida_c = SAIDA_C.with_name(f"validacao_tematica_{avaliador}.csv") if avaliador else SAIDA_C
    tarefas = [(aba_c, saida_c, CAMPOS_C + PREENCHER_C)]
    if ABA_G in wb.sheetnames:
        tarefas.append((ABA_G, SAIDA_G, CAMPOS_G + PREENCHER_G))
    for aba, destino, campos in tarefas:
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
DIVERGENCIAS = Path("dados/validacao_divergencias.xlsx")
COLS_HUM = ["id_amostra", "link_abre", "categoria_principal", "categoria_secundaria", "granularidade"]


def acad(cat):
    return bool(cat) and cat != "nao_academica"


def kappa_simples(a, b):
    n = len(a)
    if not n:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    cats = set(a) | set(b)
    pe = sum((list(a).count(c) / n) * (list(b).count(c) / n) for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def normalizar(t):
    """Aceita a planilha nova (categoria, o_que_traz) e a antiga (categoria_principal/secundaria, granularidade)."""
    if "categoria" in t.columns:
        t["categoria_principal"] = t["categoria"]
    if "categoria_secundaria" not in t.columns:
        t["categoria_secundaria"] = ""
    if "o_que_traz" in t.columns:
        t["granularidade"] = t["o_que_traz"].map(lambda v: O_QUE_TRAZ.get(v, v))
    if "granularidade" not in t.columns:
        t["granularidade"] = ""
    return t


def concordancia_pares(tabs, out):
    """Concordância entre cada par de avaliadores nas linhas que ambos classificaram (link aberto e categoria)."""
    nomes = list(tabs)
    for k, a_ in enumerate(nomes):
        for b_ in nomes[k + 1:]:
            m = tabs[a_][COLS_HUM].merge(tabs[b_][COLS_HUM], on="id_amostra", suffixes=("_a", "_b"))
            if m.empty:
                continue
            ca, cb = list(m.categoria_principal_a), list(m.categoria_principal_b)
            aa, ab = [acad(c) for c in ca], [acad(c) for c in cb]
            g = m[(m.granularidade_a != "") & (m.granularidade_b != "")]
            ga, gb = list(g.granularidade_a), list(g.granularidade_b)
            pct = lambda x, y: 100 * sum(i == j for i, j in zip(x, y)) / len(x)
            out += [f"## Concordância entre {a_} e {b_} ({len(m)} conjuntos em comum)",
                    f"Categoria: concordância {pct(ca, cb):.1f}%; kappa de Cohen {kappa_simples(ca, cb):.2f}.",
                    f"Acadêmico ou não: concordância {pct(aa, ab):.1f}%; kappa de Cohen {kappa_simples(aa, ab):.2f}."]
            if len(g):
                out.append(f"O que o conjunto traz ({len(g)} com resposta dos dois): concordância {pct(ga, gb):.1f}%; "
                           f"kappa de Cohen {kappa_simples(ga, gb):.2f}.")
            out.append("")


def referencia_humana(out, referencia=None):
    """Junta as planilhas importadas. Retorna a classificação de referência e acrescenta a concordância a 'out'.

    Com 'referencia', a classificação dessa pessoa é a referência (todas as linhas que ela classificou) e as
    demais servem só para medir a concordância entre avaliadores, sem consenso."""
    arquivos = sorted(SAIDA_C.parent.glob("validacao_tematica_*.csv"))
    if not arquivos:
        return normalizar(pd.read_csv(SAIDA_C, dtype=str).fillna(""))[COLS_HUM]
    tabs = {f.stem.removeprefix("validacao_tematica_"): normalizar(pd.read_csv(f, dtype=str).fillna(""))
            for f in arquivos}
    for nome, t in tabs.items():
        t.drop(t[(t.link_abre != "sim") | (t.categoria_principal == "")].index, inplace=True)
    if referencia:
        if referencia not in tabs:
            sys.exit(f"Avaliador {referencia} não importado; disponíveis: {', '.join(tabs)}")
        tabs = {referencia: tabs[referencia], **{k: v for k, v in tabs.items() if k != referencia}}
        out += [f"Referência: {referencia}. Outros avaliadores (só concordância): "
                f"{', '.join(k for k in tabs if k != referencia) or 'nenhum'}.", ""]
        concordancia_pares(tabs, out)
        return tabs[referencia][COLS_HUM]
    nomes = list(tabs)
    ids = {n_: set(t.id_amostra) for n_, t in tabs.items()}
    if len(nomes) == 1 or not any(ids[a_] & ids[b_] for k, a_ in enumerate(nomes) for b_ in nomes[k + 1:]):
        out += [f"Avaliadores: {', '.join(nomes)} (linhas divididas entre eles).", ""]
        return pd.concat(tabs.values(), ignore_index=True)[COLS_HUM]
    # mesmas linhas classificadas por duas pessoas: concordância e divergências (usa os dois primeiros)
    a_, b_ = nomes[:2]
    m = tabs[a_][COLS_HUM].merge(tabs[b_][COLS_HUM], on="id_amostra", suffixes=(f"_{a_}", f"_{b_}"))
    ca, cb = m[f"categoria_principal_{a_}"], m[f"categoria_principal_{b_}"]
    out += [f"## Concordância entre avaliadores ({a_} e {b_}, {len(m)} conjuntos em comum)",
            f"Categoria principal: concordância {100 * (ca == cb).mean():.1f}%; kappa de Cohen "
            f"{kappa_simples(list(ca), list(cb)):.2f}.",
            f"Acadêmico ou não: concordância {100 * (ca.map(acad) == cb.map(acad)).mean():.1f}%; kappa de Cohen "
            f"{kappa_simples(list(ca.map(acad)), list(cb.map(acad))):.2f}.", ""]
    ga, gb = m[f"granularidade_{a_}"], m[f"granularidade_{b_}"]
    out.insert(len(out) - 1, f"O que o conjunto traz: concordância {100 * (ga == gb).mean():.1f}%; kappa de Cohen "
                             f"{kappa_simples(list(ga), list(gb)):.2f}.")
    div = m[(ca != cb) | (ga != gb)]
    traz_inv = {v: k for k, v in O_QUE_TRAZ.items()}
    consenso_cat, consenso_traz = {}, {}
    if DIVERGENCIAS.exists():
        antigo = pd.read_excel(DIVERGENCIAS, dtype=str).fillna("")
        consenso_cat = dict(zip(antigo.id_amostra, antigo.consenso_categoria))
        consenso_traz = dict(zip(antigo.id_amostra, antigo.consenso_o_que_traz))
    gab = pd.read_csv(GABARITO, dtype=str).set_index("id_amostra")
    linhas_div = []
    for _, r in div.iterrows():
        i_ = r.id_amostra
        cat_a, cat_b = r[f"categoria_principal_{a_}"], r[f"categoria_principal_{b_}"]
        tr_a, tr_b = traz_inv.get(r[f"granularidade_{a_}"], ""), traz_inv.get(r[f"granularidade_{b_}"], "")
        linhas_div.append({
            "id_amostra": i_, "titulo": gab.titulo.get(i_, ""), "link": gab.link.get(i_, ""),
            f"categoria_{a_}": cat_a, f"categoria_{b_}": cat_b,
            "consenso_categoria": consenso_cat.get(i_) or (cat_a if cat_a == cat_b else ""),
            f"o_que_traz_{a_}": tr_a, f"o_que_traz_{b_}": tr_b,
            "consenso_o_que_traz": consenso_traz.get(i_) or (tr_a if tr_a == tr_b else ""),
            "observacao": ""})
    gravar_divergencias(linhas_div)
    pendentes = sum(1 for l in linhas_div if not l["consenso_categoria"] or not l["consenso_o_que_traz"])
    out += [f"Divergências: {len(div)} conjuntos (em {DIVERGENCIAS}); sem consenso ainda: {pendentes}.", ""]
    ref = m[["id_amostra", f"link_abre_{a_}", f"categoria_principal_{a_}", f"categoria_secundaria_{a_}",
             f"granularidade_{a_}"]].copy()
    ref.columns = COLS_HUM
    ref["categoria_principal"] = [consenso_cat.get(i) or c for i, c in zip(ref.id_amostra, ref.categoria_principal)]
    ref["granularidade"] = [O_QUE_TRAZ.get(consenso_traz.get(i, ""), g) for i, g in zip(ref.id_amostra, ref.granularidade)]
    if pendentes:
        out += [f"ATENÇÃO: {pendentes} divergências sem consenso; nelas, vale provisoriamente a classificação "
                f"de {a_}.", ""]
    return ref


def gravar_divergencias(linhas):
    """Planilha da reunião de consenso: as duas respostas lado a lado e colunas amarelas para o consenso."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Divergências"
    campos = list(linhas[0]) if linhas else ["id_amostra"]
    ws.append(campos)
    for c in ws[1]:
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for l in linhas:
        ws.append([l[k] for k in campos])
    n = len(linhas) + 1
    preencher = {"consenso_categoria", "consenso_o_que_traz", "observacao"}
    for row in ws.iter_rows(min_row=2, max_row=n):
        for c in row:
            campo = campos[c.column - 1]
            c.font, c.border = FONTE, BORDA
            c.fill = AMARELO if campo in preencher else CINZA
            c.alignment = Alignment(wrap_text=campo in ("titulo", "observacao"), vertical="top")
            if campo == "link" and c.value:
                c.hyperlink, c.font = c.value, Font(name="Arial", size=10, color="0563C1", underline="single")
    for j, campo in enumerate(campos, 1):
        ws.column_dimensions[get_column_letter(j)].width = {"titulo": 40, "link": 30, "observacao": 40}.get(campo, 22)
        opcoes = OPCOES_CATEGORIA if campo == "consenso_categoria" else (
            list(O_QUE_TRAZ) if campo == "consenso_o_que_traz" else None)
        if opcoes and n > 1:
            dv = DataValidation(type="list", formula1='"' + ",".join(opcoes) + '"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{get_column_letter(j)}2:{get_column_letter(j)}{n}")
    ws.freeze_panes = "C2"
    wb.save(DIVERGENCIAS)


REPLICAS = 2000


def avaliar(referencia=None, saida="resultados/validacao_tematica.md"):
    gab = pd.read_csv(GABARITO)
    out = []
    hum = referencia_humana(out, referencia)
    d = gab.merge(hum, on="id_amostra")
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

    out = [f"# Validação da classificação temática ({len(d)} conjuntos classificados)", ""] + out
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
    # estimativas ponderadas para o universo, com intervalos de 95% por bootstrap estratificado
    def estimar(sub):
        tam_ = sub.groupby("estrato").id_amostra.transform("count")
        w = sub.populacao_estrato / tam_
        pa = (w * sub.auto_acad).sum() / w.sum()
        ph = (w * sub.hum_acad).sum() / w.sum()
        po = (w * (sub.auto_acad == sub.hum_acad)).sum() / w.sum()
        pe = pa * ph + (1 - pa) * (1 - ph)
        return pa, ph, po, (po - pe) / (1 - pe) if pe < 1 else float("nan")

    rng = random.Random(SEMENTE)
    for fonte, sub in d.groupby("fonte"):
        est_auto, est_hum, po, kappa = estimar(sub)
        grupos = [g_ for _, g_ in sub.groupby("estrato")]
        reps = []
        for _ in range(REPLICAS):
            amostra = pd.concat([g_.iloc[[rng.randrange(len(g_)) for _ in range(len(g_))]] for g_ in grupos])
            reps.append(estimar(amostra))
        ic = lambda k: tuple(pd.Series([r[k] for r in reps]).quantile([0.025, 0.975]))
        (h1, h2), (o1, o2), (k1, k2) = ic(1), ic(2), ic(3)
        out += [f"## {fonte}",
                f"Escopo acadêmico estimado: regra {100 * est_auto:.1f}%; humano {100 * est_hum:.1f}% "
                f"(IC 95%: {100 * h1:.1f}–{100 * h2:.1f}%).",
                f"Concordância (ponderada): {100 * po:.1f}% (IC 95%: {100 * o1:.1f}–{100 * o2:.1f}%); "
                f"kappa de Cohen: {kappa:.2f} (IC 95%: {k1:.2f}–{k2:.2f}).", ""]
    out += [f"Intervalos: bootstrap estratificado por fonte e estrato, {REPLICAS} réplicas, semente {SEMENTE}.", ""]
    d["categoria_ref"] = d.categoria_principal.map(lambda c: CATEGORIAS_PLANILHA.get(c, c))
    gr = pd.crosstab(d[d.hum_acad].categoria_ref, d[d.hum_acad].granularidade, margins=True, margins_name="Total")
    out += ["## O que os conjuntos acadêmicos trazem (lista de registros, só totais ou documento)",
            "individual = lista de registros; agregado = só totais; nao_se_aplica = documento ou texto.",
            gr.to_markdown(), ""]
    Path(saida).write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gerar")
    g.add_argument("--rodada", required=True)
    i = sub.add_parser("importar")
    i.add_argument("--entrada", required=True)
    i.add_argument("--avaliador", help="iniciais de quem preencheu (uma planilha por pessoa)")
    sub.add_parser("planilha")
    v = sub.add_parser("avaliar")
    v.add_argument("--referencia", help="avaliador cuja classificação é a referência; os demais só medem a concordância")
    v.add_argument("--saida", default="resultados/validacao_tematica.md")
    a = ap.parse_args()
    {"gerar": lambda: gerar(a.rodada), "planilha": planilha, "importar": lambda: importar(a.entrada, a.avaliador), "avaliar": lambda: avaliar(a.referencia, a.saida)}[a.cmd]()


if __name__ == "__main__":
    main()
