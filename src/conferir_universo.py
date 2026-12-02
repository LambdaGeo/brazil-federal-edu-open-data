"""Confere dados/universo.csv com o cadastro oficial do MEC (e-MEC) publicado no dados.gov.br.

Baixa o conjunto "Sistema e-MEC - Instituições de Educação Superior do Brasil" pela API do dados.gov.br (usa o
token em DADOS_GOV_BR_CHAVE ou no arquivo .env), filtra as instituições públicas federais que são universidades,
institutos federais ou CEFETs e compara com o universo do estudo.

Uso:
    python src/conferir_universo.py                       # baixa pelo dados.gov.br (token no .env)
    python src/conferir_universo.py --arquivo lista.csv   # usa um arquivo já baixado

Saídas em resultados/conferencia_universo/:
    emec_bruto.<ext>          arquivo original baixado
    emec_federais.csv         instituições federais do e-MEC (universidades, institutos, CEFETs)
    conferencia.csv           cada instituição, com situação: nos_dois, so_no_emec, so_no_universo
    conferencia.md            resumo
"""
import io
import os
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parent))
from coletar_dados_gov_br import carregar_env, get, paginar  # noqa: E402

NOME_CONJUNTO = "sistema-e-mec---instituicoes-de-educacao-superior-do-brasil"
# siglas do e-MEC que diferem das usadas no universo do estudo
SIGLAS_EMEC = {"IF CATARINENSE": "IFC", "IFSEMG": "IFSUDESTEMG", "IF SUL DE MINAS": "IFSULDEMINAS",
               "IF SERTAO-PE": "IFSERTAOPE", "IF FLUMINENSE": "IFF", "IFSPB": "IFSERTAOPB",
               "IFFARROUPILHA": "IFFAR", "IF GOIANO": "IFGOIANO", "UFCIRJ": "UFCI-RJ", "UFCIMG": "UFCI-MG",
               "CP II": "CPII"}
# públicas com "Federal" no nome que não são federais
NAO_FEDERAIS = {"UNDF"}
# federais cujo nome não tem "Federal"
FEDERAIS_SEM_PALAVRA = {"UNB", "UNILAB", "CP II"}
SAIDA = Path("resultados/conferencia_universo")


def n(s):
    s = unicodedata.normalize("NFKD", str(s))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c)).lower()).strip()


def localizar_conjunto(chave):
    lista = paginar("/conjuntos-dados", {"nomeConjuntoDados": "e-MEC"}, chave, max_paginas=5)
    lista += paginar("/conjuntos-dados", {"nomeConjuntoDados": "Instituições de Educação Superior"}, chave,
                     max_paginas=5)
    for c in lista:
        if c.get("nome") == NOME_CONJUNTO:
            return c
    cands = [c for c in lista if "e-mec" in n(c.get("title")) and "institui" in n(c.get("title"))]
    if not cands:
        sys.exit("Conjunto do e-MEC não encontrado na API. Títulos vistos: "
                 + "; ".join(str(c.get("title")) for c in lista[:15]))
    return cands[0]


def baixar_recurso(detalhe):
    recursos = detalhe.get("recursos") or detalhe.get("resources") or []
    print("Recursos do conjunto:")
    for r in recursos:
        print("  -", r.get("titulo") or r.get("name"), "|", r.get("formato") or r.get("format"), "|",
              r.get("link") or r.get("url"))
    preferidos = sorted(recursos, key=lambda r: 0 if str(r.get("formato") or r.get("format")).lower()
                        in ("csv", "zip") else 1)
    for r in preferidos:
        url = r.get("link") or r.get("url")
        if not url:
            continue
        resp = requests.get(url, timeout=300, headers={"User-Agent": "auditoria-dados-abertos-ifes/1.0"})
        if resp.status_code == 200 and len(resp.content) > 1000:
            return url, resp.content
        print(f"  falhou {url}: HTTP {resp.status_code}")
    sys.exit("Nenhum recurso do conjunto pôde ser baixado.")


def ler_tabela(url, conteudo):
    ext = Path(url.split("?")[0]).suffix.lower() or ".csv"
    (SAIDA / f"emec_bruto{ext}").write_bytes(conteudo)
    if ext == ".zip":
        z = zipfile.ZipFile(io.BytesIO(conteudo))
        nome = next(x for x in z.namelist() if x.lower().endswith((".csv", ".txt", ".xlsx")))
        conteudo, ext = z.read(nome), Path(nome).suffix.lower()
    if ext == ".xlsx":
        return pd.read_excel(io.BytesIO(conteudo))
    for enc in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(conteudo), sep=None, engine="python", encoding=enc, dtype=str)
        except UnicodeDecodeError:
            continue
    sys.exit("Não foi possível ler o arquivo do e-MEC.")


def coluna(df, *padroes):
    for p in padroes:
        for c in df.columns:
            if re.search(p, n(c)):
                return c
    return None


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--arquivo", help="CSV do e-MEC já baixado (dispensa o token)")
    a = ap.parse_args()
    SAIDA.mkdir(parents=True, exist_ok=True)
    if a.arquivo:
        url, conteudo = a.arquivo, Path(a.arquivo).read_bytes()
    else:
        carregar_env()
        chave = os.environ.get("DADOS_GOV_BR_CHAVE", "").strip()
        if not chave:
            sys.exit("Defina DADOS_GOV_BR_CHAVE no .env (token em dados.gov.br > Minha Conta) ou use --arquivo.")
        conj = localizar_conjunto(chave)
        print("Conjunto:", conj.get("title"), "| id:", conj.get("id"))
        detalhe = get(f"/conjuntos-dados/{conj['id']}", {}, chave) or {}
        url, conteudo = baixar_recurso(detalhe)
    df = ler_tabela(url, conteudo)
    print(f"Arquivo: {url} | {len(df)} linhas | colunas: {list(df.columns)}")

    c_nome = coluna(df, r"^no_ies$|nome.*(ies|instituic)|^nome$|^instituic")
    c_sit = coluna(df, r"situacao")
    c_sigla = coluna(df, r"sigla")
    c_cat = coluna(df, r"categoria.*admin|^categoria|cat_adm|tp_categoria")
    c_org = coluna(df, r"organiza.*academ|org_acad|tp_organiza")
    print("Colunas usadas -> nome:", c_nome, "| sigla:", c_sigla, "| categoria:", c_cat, "| organização:", c_org)
    if not c_nome:
        sys.exit("Coluna de nome não identificada; envie a lista de colunas acima.")

    fed = df.copy()
    if c_sit:
        fed = fed[fed[c_sit].map(n).isin(["ativa", "em atividade"])]
    sig = fed[c_sigla].fillna("").map(lambda x: n(x).upper()) if c_sigla else pd.Series("", index=fed.index)
    if c_cat and fed[c_cat].map(n).str.contains("federal").any():
        fed = fed[fed[c_cat].map(n).str.contains("federal", na=False)]
    elif c_cat:  # categoria só distingue pública/privada: federais pelo nome
        fed = fed[fed[c_cat].map(n).str.contains("public", na=False)]
        sig = sig.loc[fed.index]
        nome = fed[c_nome].map(n)
        fed = fed[(nome.str.contains("federal") & ~nome.str.contains("distrito federal")) | sig.isin(FEDERAIS_SEM_PALAVRA)]
    sig = sig.loc[fed.index]
    fed = fed[~sig.isin(NAO_FEDERAIS)]
    org = fed[c_org].map(n) if c_org else fed[c_nome].map(n)
    fed = fed[org.str.contains(r"universidade|instituto federal|centro federal|cefet", na=False)
              | fed[c_nome].map(n).str.contains(r"centro federal|cefet", na=False)]
    fed = fed.drop_duplicates(subset=[c_nome])
    fed.to_csv(SAIDA / "emec_federais.csv", index=False)

    uni = pd.read_csv("dados/universo.csv", dtype=str).fillna("")
    chaves_uni = {n(r.nome): r.sigla for r in uni.itertuples()} | {n(r.sigla): r.sigla for r in uni.itertuples()}
    linhas, achados = [], set()
    for _, r in fed.iterrows():
        nome, sigla = n(r[c_nome]), n(r[c_sigla]) if c_sigla else ""
        traduzida = SIGLAS_EMEC.get(sigla.upper())
        sig_uni = chaves_uni.get(nome) or chaves_uni.get(sigla) or (traduzida if traduzida in set(uni.sigla) else None)
        if sig_uni:
            achados.add(sig_uni)
        linhas.append({"situacao": "nos_dois" if sig_uni else "so_no_emec", "sigla_universo": sig_uni or "",
                       "nome_emec": r[c_nome], "sigla_emec": r[c_sigla] if c_sigla else "",
                       "organizacao_emec": r[c_org] if c_org else ""})
    for r in uni.itertuples():
        if r.sigla not in achados:
            linhas.append({"situacao": "so_no_universo", "sigla_universo": r.sigla, "nome_emec": "",
                           "sigla_emec": "", "organizacao_emec": f"(universo: {r.nome}; {r.situacao})"})
    conf = pd.DataFrame(linhas).sort_values(["situacao", "sigla_universo", "nome_emec"])
    conf.to_csv(SAIDA / "conferencia.csv", index=False)

    md = ["# Conferência do universo com o e-MEC", "", f"Fonte: {url}", "",
          f"Instituições federais no e-MEC (universidades, institutos, CEFETs): {len(fed)}",
          f"No universo do estudo: {len(uni)}", "", conf.situacao.value_counts().to_frame("n").to_markdown(), "",
          "## Só no e-MEC (podem faltar no universo)", conf[conf.situacao == "so_no_emec"].to_markdown(index=False),
          "", "## Só no universo (conferir nome, sigla ou se já existem no e-MEC)",
          conf[conf.situacao == "so_no_universo"].to_markdown(index=False)]
    (SAIDA / "conferencia.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
