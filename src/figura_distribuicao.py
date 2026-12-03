"""Figura 1 do artigo: distribuição, entre os portais CKAN, da proporção de conjuntos sem licença e sem modificação
há mais de três anos.

Uso:
    python src/figura_distribuicao.py --rodada resultados/consolidado --referencia 2026-12-03
Saída: <rodada>/figura_distribuicao.png (e .csv com os valores por instituição)
"""
import argparse
import sys
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from numeros_artigo import licenca_cat  # noqa: E402

FAIXAS = [-0.001, 0, 10, 25, 50, 75, 100]
ROTULOS = ["0", "até 10", "10–25", "25–50", "50–75", "75–100"]
COR, TEXTO, SECUNDARIO = "#257de0", "#191919", "#666666"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodada", required=True)
    ap.add_argument("--referencia", required=True)
    a = ap.parse_args()
    rod = Path(a.rodada)
    c = pd.read_csv(rod / "descoberta/catalogo.csv", low_memory=False)
    pac = c[c.fonte == "ckan"].drop_duplicates(["sigla", "pacote_id"]).copy()
    ref = pd.Timestamp(a.referencia, tz="UTC")
    pac["sem_licenca"] = pac.licenca.map(licenca_cat) == "não especificada ou ausente"
    pac["mais_3_anos"] = (ref - pd.to_datetime(pac.pacote_modificado, errors="coerce", utc=True)).dt.days / 365.25 > 3
    por = 100 * pac.groupby("sigla")[["sem_licenca", "mais_3_anos"]].mean()
    por.round(1).to_csv(rod / "figura_distribuicao.csv")

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, eixos = plt.subplots(1, 2, figsize=(6.3, 2.6), sharey=True)
    for ax, col, tit in zip(eixos, ["sem_licenca", "mais_3_anos"],
                            ["(a) Sem licença", "(b) Sem modificação há mais de 3 anos"]):
        n = pd.cut(por[col], FAIXAS, labels=ROTULOS).value_counts().reindex(ROTULOS)
        barras = ax.bar(range(len(n)), n.values, width=0.78, color=COR, edgecolor="white", linewidth=1)
        for b, v in zip(barras, n.values):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.6, str(v), ha="center", va="bottom", color=TEXTO, fontsize=8)
        ax.set_xticks(range(len(n)), ROTULOS, rotation=0, fontsize=7.5, color=SECUNDARIO)
        ax.set_title(tit, fontsize=9, color=TEXTO, loc="left")
        ax.set_xlabel("% dos conjuntos do portal", fontsize=8, color=SECUNDARIO)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color("#cccccc")
        ax.tick_params(axis="y", length=0, colors=SECUNDARIO)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="y", color="#e6e6e6", linewidth=0.6)
        ax.set_axisbelow(True)
    eixos[0].set_ylabel("Instituições (portais CKAN)", fontsize=8, color=SECUNDARIO)
    eixos[1].set_ylim(0, 40)
    eixos[0].set_ylim(0, 40)
    fig.tight_layout()
    fig.savefig(rod / "figura_distribuicao.png", dpi=300)
    print(por.describe().round(1))


if __name__ == "__main__":
    main()
