"""Converte as planilhas de verificação manual entre CSV (usado pelos scripts) e Excel (para quem preenche).

Uso:
    python src/planilha_verificacao.py exportar --saida docs/verificacao_manual.xlsx
    python src/planilha_verificacao.py importar --entrada verificacao_preenchida.xlsx

'exportar' lê dados/verificacao_manual.csv e dados/pda_cgu.csv e gera um Excel com instruções, células a
preencher em amarelo e listas suspensas. 'importar' lê o Excel preenchido e regrava os dois CSV.
"""
import argparse
import csv
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ABA_A = "A - Sem dado aberto"
ABA_B = "B - PDA"
CSV_A = Path("dados/verificacao_manual.csv")
CSV_B = Path("dados/pda_cgu.csv")

# valores permitidos nas colunas a preencher
LISTAS = {
    "tem_portal_proprio": ["sim", "nao"],
    "publica_no_dados_gov_br": ["sim", "so_catalogado", "nao"],
    "tem_cursos": ["sim", "agregado", "nao"],
    "tem_docentes": ["sim", "agregado", "nao"],
    "tem_discentes": ["sim", "agregado", "nao"],
    "situacao_pda": ["publicado", "vencido", "em_elaboracao", "sem_pda", "nao_consta_no_painel"],
}
PREENCHER_A = ["tem_portal_proprio", "url_portal", "publica_no_dados_gov_br", "tem_cursos", "tem_docentes",
               "tem_discentes", "observacao", "verificado_por", "data_verificacao"]
PREENCHER_B = ["situacao_pda", "vigencia_pda", "url_pda", "data_consulta", "observacao"]

FONTE = Font(name="Arial", size=10)
NEGRITO = Font(name="Arial", size=10, bold=True)
TITULO = Font(name="Arial", size=14, bold=True)
AMARELO = PatternFill("solid", fgColor="FFF2CC")
CINZA = PatternFill("solid", fgColor="E7E6E6")
CABECALHO = PatternFill("solid", fgColor="D9E1F2")
FINA = Side(style="thin", color="BFBFBF")
BORDA = Border(left=FINA, right=FINA, top=FINA, bottom=FINA)

INSTRUCOES = [
    ("Verificação manual — dados abertos das instituições federais de ensino", TITULO),
    ("", None),
    ("Este arquivo tem duas tarefas, uma em cada aba. O roteiro completo está no guia em Word.", FONTE),
    ("", None),
    ("Como preencher", NEGRITO),
    ("• Preencha só as células AMARELAS. As células cinza já vêm preenchidas pela coleta automática: não altere.", FONTE),
    ("• Onde houver uma seta na célula, escolha o valor na lista. Não digite outros valores nessas colunas.", FONTE),
    ("• Datas no formato AAAA-MM-DD (por exemplo, 2026-12-03). Em 'verificado_por', use suas iniciais.", FONTE),
    ("• Sempre copie o endereço (URL) do que encontrar. Em caso de dúvida, explique em 'observacao'.", FONTE),
    ("", None),
    ("Aba A — Sem dado aberto (14 instituições)", NEGRITO),
    ("Confirmar se a instituição publica dados abertos em portal próprio ou no dados.gov.br.", FONTE),
    ("• tem_portal_proprio: 'sim' só se houver arquivos de dados para baixar (CSV, XLS, JSON...).", FONTE),
    ("  Não contam: PDA em PDF, Portal da Transparência, painéis de gráficos sem download, relatórios em PDF.", FONTE),
    ("• publica_no_dados_gov_br: 'sim' (conjuntos com arquivo), 'so_catalogado' (só cadastro, sem arquivo) ou 'nao'.", FONTE),
    ("• tem_cursos / tem_docentes / tem_discentes: 'sim' (um registro por curso ou pessoa), 'agregado' (só totais) ou 'nao'.", FONTE),
    ("  Listas de 'servidores' misturam docentes e técnicos: só marque docentes se der para separá-los.", FONTE),
    ("", None),
    ("Aba B — PDA (110 instituições)", NEGRITO),
    ("Anotar a situação do Plano de Dados Abertos no painel da CGU:", FONTE),
    ("https://centralpaineis.cgu.gov.br/visualizar/dadosabertos", FONTE),
    ("• situacao_pda: use a classificação do painel. Se a instituição não aparecer, escolha 'nao_consta_no_painel'.", FONTE),
    ("• vigencia_pda: período do plano, por exemplo 2024-2026. url_pda: endereço do PDA no site da instituição.", FONTE),
    ("• Anote na 'observacao' da primeira linha o mês de referência mostrado pelo painel.", FONTE),
    ("", None),
    ("Exemplo de linha preenchida (aba A)", NEGRITO),
]
EXEMPLO_A = {"sigla": "UFXX", "tem_portal_proprio": "nao", "url_portal": "",
             "publica_no_dados_gov_br": "so_catalogado", "tem_cursos": "nao", "tem_docentes": "nao",
             "tem_discentes": "nao",
             "observacao": "PDA 2025-2027 publicado em ufxx.edu.br/pda; 12 conjuntos no dados.gov.br sem arquivo",
             "verificado_por": "ABC", "data_verificacao": "2026-12-03"}


def ler_csv(caminho):
    with open(caminho, encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def montar_aba(ws, campos, linhas, preencher):
    ws.append(campos)
    for c in ws[1]:
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for linha in linhas:
        ws.append([linha.get(k, "") for k in campos])
    n = len(linhas) + 1
    for row in ws.iter_rows(min_row=2, max_row=n):
        for c in row:
            campo = campos[c.column - 1]
            c.font, c.border = FONTE, BORDA
            c.fill = AMARELO if campo in preencher else CINZA
            c.alignment = Alignment(wrap_text=campo in ("nome", "observacao", "organizacao_dados_gov_br"),
                                    vertical="top")
    for j, campo in enumerate(campos, 1):
        largura = {"nome": 38, "observacao": 50, "url_portal": 32, "url_pda": 32,
                   "organizacao_dados_gov_br": 34, "url_encontrada_automaticamente": 30}.get(campo, 16)
        ws.column_dimensions[get_column_letter(j)].width = largura
        if campo in LISTAS and n > 1:
            dv = DataValidation(type="list", formula1='"' + ",".join(LISTAS[campo]) + '"', allow_blank=True,
                                showErrorMessage=True, errorTitle="Valor inválido",
                                error="Escolha um valor da lista.")
            ws.add_data_validation(dv)
            dv.add(f"{get_column_letter(j)}2:{get_column_letter(j)}{n}")
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(campos))}{n}"


def exportar(saida):
    campos_a, linhas_a = ler_csv(CSV_A)
    campos_b, linhas_b = ler_csv(CSV_B)
    wb = Workbook()
    ins = wb.active
    ins.title = "Instruções"
    for texto, fonte in INSTRUCOES:
        ins.append([texto])
        if fonte:
            ins.cell(ins.max_row, 1).font = fonte
    ins.append(list(EXEMPLO_A))
    for c in ins[ins.max_row]:
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
    ins.append(list(EXEMPLO_A.values()))
    for c in ins[ins.max_row]:
        c.font, c.fill, c.border = FONTE, AMARELO, BORDA
    ins.column_dimensions["A"].width = 16
    for j in range(2, len(EXEMPLO_A) + 1):
        ins.column_dimensions[get_column_letter(j)].width = 16
    montar_aba(wb.create_sheet(ABA_A), campos_a, linhas_a, PREENCHER_A)
    montar_aba(wb.create_sheet(ABA_B), campos_b, linhas_b, PREENCHER_B)
    wb.save(saida)
    print(f"{saida}: {len(linhas_a)} linhas na aba A, {len(linhas_b)} na aba B")


def importar(entrada):
    wb = load_workbook(entrada, data_only=True)
    for aba, destino in ((ABA_A, CSV_A), (ABA_B, CSV_B)):
        ws = wb[aba]
        linhas = [["" if v is None else str(v).strip() for v in row] for row in ws.iter_rows(values_only=True)]
        campos, dados = linhas[0], [l for l in linhas[1:] if any(l)]
        campos_atuais, _ = ler_csv(destino)
        if campos != campos_atuais:
            raise SystemExit(f"As colunas da aba '{aba}' não batem com {destino}; não importado.")
        invalidos = [(i + 2, c, l[j]) for i, l in enumerate(dados) for j, c in enumerate(campos)
                     if c in LISTAS and l[j] and l[j] not in LISTAS[c]]
        if invalidos:
            raise SystemExit(f"Valores fora da lista na aba '{aba}' (linha, coluna, valor): {invalidos[:10]}")
        with open(destino, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(campos)
            w.writerows(dados)
        print(f"{destino}: {len(dados)} linhas importadas de '{aba}'")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("exportar")
    e.add_argument("--saida", default="docs/verificacao_manual.xlsx")
    i = sub.add_parser("importar")
    i.add_argument("--entrada", required=True)
    a = ap.parse_args()
    exportar(a.saida) if a.cmd == "exportar" else importar(a.entrada)


if __name__ == "__main__":
    main()
