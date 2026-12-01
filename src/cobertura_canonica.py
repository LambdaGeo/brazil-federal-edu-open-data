"""Cobertura de campos canônicos das coleções acadêmicas, a partir dos nomes de coluna já auditados.

O conjunto mínimo de atributos por coleção segue os atributos levantados pelo projeto em 2023 para cursos,
docentes e discentes. Cada atributo é reconhecido por uma expressão regular sobre o nome da coluna (normalizado:
minúsculas, sem acento). As regras estão em SCHEMA e a correspondência resultante, nome a nome, é gravada para
revisão humana em dados/mapa_colunas.csv.

Uso:
    python src/cobertura_canonica.py --rodada resultados/2026-12-01-r2
"""
import argparse
import re
import unicodedata
from pathlib import Path

import pandas as pd

SCHEMA = {
    "docentes": {
        "nome": r"^nome$|^nome_(do_)?(servidor|docente|professor|funcionario)$|^servidor$|^docente$|^professor$",
        "matricula": r"siape|matricula|^id_servidor$|codigo_servidor|^vinculo_servidor$",
        "sexo": r"^sexo$|genero|^sg_sexo$",
        "titulacao": r"titulac|formac|escolaridade",
        "cargo": r"^cargo|categoria|^classe|cargo_emprego",
        "lotacao": r"lotac|unidade|exercicio|^campus|setor|departamento",
        "regime": r"regime|jornada",
    },
    "discentes": {
        "nome": r"^nome$|^nome_(do_)?(discente|aluno|estudante)$|^discente$|^aluno$",
        "matricula": r"matricula|^ra$|^id_discente$|^id_aluno$",
        "sexo": r"^sexo$|genero|^sg_sexo$",
        "curso": r"^curso$|nome_(do_)?curso|^nm_curso$|cod(igo)?_curso|^id_curso$|^co_curso$",
        "ingresso": r"ingresso|^ano_entrada$",
        "situacao": r"^situacao|^status|situacao_(discente|aluno|matricula)|^nm_situacao",
        "campus": r"^campus|unidade",
    },
    "cursos": {
        "nome": r"^curso$|^nome$|nome_(do_)?curso|^nm_curso$",
        "codigo": r"^codigo$|cod(igo)?_curso|^id_?curso$|codigo_inep|^co_curso$|^cod$",
        "modalidade": r"modalidade|tipo_oferta|^oferta$",
        "nivel": r"^nivel|^grau|titulacao|tipo_curso",
        "turno": r"turno",
        "campus": r"^campus|unidade",
    },
}


def normaliza(nome):
    n = unicodedata.normalize("NFKD", str(nome))
    return "".join(c for c in n if not unicodedata.combining(c)).strip().lower().replace(" ", "_")


def campo_de(colecao, coluna):
    n = normaliza(coluna)
    for campo, rx in SCHEMA[colecao].items():
        if re.search(rx, n):
            return campo
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodada", required=True)
    ap.add_argument("--mapa", default="dados/mapa_colunas.csv")
    a = ap.parse_args()
    rod = Path(a.rodada)

    arq = sorted(rod.glob("auditoria_novas_*.csv"))[0]
    d = pd.read_csv(arq)
    d = d[(d.status == "ok") & d.colecao.isin(SCHEMA)].copy()
    d["cols"] = d.colunas.fillna("").map(lambda s: [c for c in s.split(";") if c])

    # tabela de correspondência, nome a nome, para revisão
    linhas = []
    for col, sub in d.groupby("colecao"):
        inst = {}
        for i, cols in zip(sub.instituicao, sub.cols):
            for c in set(cols):
                inst.setdefault(c, set()).add(i)
        for c, s in inst.items():
            linhas.append({"colecao": col, "coluna": c, "n_instituicoes": len(s), "campo_atribuido": campo_de(col, c),
                           "campo_revisado": "", "observacao": ""})
    mapa = pd.DataFrame(linhas).sort_values(["colecao", "n_instituicoes", "coluna"], ascending=[True, False, True])
    mp = Path(a.mapa)
    if mp.exists():  # preserva revisões já feitas
        antigo = pd.read_csv(mp, dtype=str).fillna("")
        rev = antigo[antigo.campo_revisado != ""].set_index(["colecao", "coluna"])
        for k in ("campo_revisado", "observacao"):
            mapa[k] = [rev[k].get((c, n), "") if (c, n) in rev.index else v
                       for c, n, v in zip(mapa.colecao, mapa.coluna, mapa[k])]
    mapa.to_csv(mp, index=False)

    # campo final: revisão humana quando houver, senão a regra ("-" na revisão = não é campo canônico)
    final = {(c, n): (r if r else a_) for c, n, a_, r in
             zip(mapa.colecao, mapa.coluna, mapa.campo_atribuido, mapa.campo_revisado)}
    d["achados"] = [sorted({final.get((col, c), "") for c in cols} - {"", "-"}) for col, cols in zip(d.colecao, d.cols)]
    d["cobertura_nova"] = [len(ac) / len(SCHEMA[col]) for col, ac in zip(d.colecao, d.achados)]

    out = [f"# Cobertura de campos canônicos — {rod.name}", "",
           f"Revisões humanas aplicadas: {int((mapa.campo_revisado != '').sum())} de {len(mapa)} nomes de coluna.", ""]
    res = d.groupby("colecao").agg(
        recursos=("cobertura_nova", "size"),
        nomes_de_coluna_distintos=("cols", lambda s: len({c for cols in s for c in cols})),
        cobertura_mediana=("cobertura_nova", "median"),
        cobertura_ge_50pct=("cobertura_nova", lambda s: round(100 * (s >= 0.5).mean(), 1)),
        cobertura_antiga_mediana=("cobertura_canonica", "median"),
    )
    res["campos_no_schema"] = [len(SCHEMA[c]) for c in res.index]
    out += [res.round(3).to_markdown(), ""]
    freq = []
    for col, sub in d.groupby("colecao"):
        for campo in SCHEMA[col]:
            freq.append({"colecao": col, "campo": campo,
                         "recursos_com_o_campo_%": round(100 * sub.achados.map(lambda a_: campo in a_).mean(), 1)})
    out += ["Frequência de cada campo canônico nos recursos legíveis:",
            pd.DataFrame(freq).to_markdown(index=False), ""]
    (rod / "cobertura_canonica.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
