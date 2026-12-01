"""Gera a planilha de verificação manual a partir de uma rodada de coleta.

Lista as instituições em funcionamento sem nenhum conjunto aberto localizado, nem em portal próprio nem no
dados.gov.br, com o que a coleta já encontrou sobre cada uma. Colunas vazias são preenchidas à mão.

Uso:
    python src/gerar_verificacao.py --rodada resultados/2026-12-01 --saida dados/verificacao_manual.csv
"""
import argparse
import csv
from pathlib import Path

import pandas as pd

A_PREENCHER = ["tem_portal_proprio", "url_portal", "publica_no_dados_gov_br", "tem_cursos", "tem_docentes",
               "tem_discentes", "observacao", "verificado_por", "data_verificacao"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodada", required=True)
    ap.add_argument("--saida", default="dados/verificacao_manual.csv")
    a = ap.parse_args()
    rod = Path(a.rodada)

    r = pd.read_csv(rod / "descoberta/resumo.csv")
    if "situacao" in r.columns:
        r = r[r.situacao == "em_funcionamento"]
    r["proprio"] = r.status_descoberta.isin(["ckan", "pagina_com_links"])

    g_path = rod / "dados_gov_br/resumo.csv"
    if g_path.exists():
        g = pd.read_csv(g_path)
        c = pd.read_csv(rod / "dados_gov_br/correspondencia.csv")[["sigla", "org_titulo"]]
        r = r.merge(g[["sigla", "n_conjuntos", "n_conjuntos_nao_abertos"]], on="sigla", how="left")
        r = r.merge(c, on="sigla", how="left")
    else:
        r["n_conjuntos"] = r["n_conjuntos_nao_abertos"] = 0
        r["org_titulo"] = ""
    r[["n_conjuntos", "n_conjuntos_nao_abertos"]] = r[["n_conjuntos", "n_conjuntos_nao_abertos"]].fillna(0).astype(int)

    alvo = r[~r.proprio & (r.n_conjuntos == 0)].sort_values(["tipo", "sigla"])
    linhas = []
    for _, x in alvo.iterrows():
        linhas.append({
            "sigla": x.sigla, "nome": x.nome, "tipo": x.tipo, "uf": x.uf, "dominio": x.dominio,
            "portal_proprio_automatico": x.status_descoberta,
            "url_encontrada_automaticamente": x.portal_url_melhor if isinstance(x.portal_url_melhor, str) else "",
            "organizacao_dados_gov_br": x.org_titulo if isinstance(x.org_titulo, str) else "(sem organização)",
            "conjuntos_abertos_dados_gov_br": x.n_conjuntos,
            "conjuntos_nao_abertos_dados_gov_br": x.n_conjuntos_nao_abertos,
            **{k: "" for k in A_PREENCHER},
        })
    with open(a.saida, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]) if linhas else ["sigla"], lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)
    print(f"{len(linhas)} instituições em {a.saida}")


if __name__ == "__main__":
    main()
