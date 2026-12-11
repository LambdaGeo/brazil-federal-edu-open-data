"""Concordância entre avaliadoras na subamostra classificada por ambas (dupla codificação parcial).

A referência da validação continua sendo a avaliadora que classificou a amostra inteira
(resultados/validacao_tematica.md). Este script só mede a confiabilidade da classificação humana
nas linhas em comum, com link aberto e categoria válida para as duas.

Uso: python src/concordancia_parcial.py A.xlsx B.xlsx NOME_A NOME_B
"""
import sys
from pathlib import Path

import pandas as pd

CATS = ["cursos", "docentes_professores", "discentes_estudantes", "projetos_pesquisa_extensao",
        "grupos_pesquisa", "tcc_dissertacoes_teses", "unidades_academicas", "outra_academica", "nao_academica"]


def kappa(a, b):
    a, b = list(a), list(b)
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return po, (po - pe) / (1 - pe) if pe < 1 else float("nan")


def ler(p):
    d = pd.read_excel(p, sheet_name="Classificação")
    return d[(d.link_abre == "sim") & d.categoria.isin(CATS)][["id_amostra", "categoria", "o_que_traz"]]


a, b, na, nb = sys.argv[1:5]
m = ler(a).merge(ler(b), on="id_amostra", suffixes=(f"_{na}", f"_{nb}"))
ca, cb = m[f"categoria_{na}"], m[f"categoria_{nb}"]
po, k = kappa(ca, cb)
acad = lambda c: c != "nao_academica"
po2, k2 = kappa(ca.map(acad), cb.map(acad))
g = m.dropna(subset=[f"o_que_traz_{na}", f"o_que_traz_{nb}"])
po3, k3 = kappa(g[f"o_que_traz_{na}"], g[f"o_que_traz_{nb}"]) if len(g) else (float("nan"),) * 2
div = m[ca != cb]
out = [f"# Concordância entre avaliadoras ({na} e {nb}) na subamostra em comum", "",
       f"Conjuntos classificados pelas duas, com link aberto e categoria válida: {len(m)}.", "",
       f"- Categoria (9 classes): concordância {100 * po:.1f}%; kappa de Cohen {k:.2f}.",
       f"- Acadêmico ou não: concordância {100 * po2:.1f}%; kappa de Cohen {k2:.2f}.",
       f"- O que o conjunto traz ({len(g)} com resposta das duas): concordância {100 * po3:.1f}%; kappa {k3:.2f}.",
       "", "## Divergências de categoria", div.to_markdown(index=False) if len(div) else "nenhuma", ""]
Path("resultados/validacao_concordancia_parcial.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
