"""Coleta, no Portal Brasileiro de Dados Abertos (dados.gov.br), as organizações e os conjuntos de dados
das instituições do universo.

A API exige uma chave pessoal: entre em dados.gov.br com a conta gov.br, abra "Minha Conta" e copie a chave
da API. Passe-a pela variável de ambiente DADOS_GOV_BR_CHAVE (não grave a chave em arquivo do repositório).

Uso:
    export DADOS_GOV_BR_CHAVE='...'
    python src/coletar_dados_gov_br.py --universo dados/universo.csv --saida-dir resultados/<data>/dados_gov_br

A organização de cada instituição vem de dados/orgs_dados_gov_br.csv (sigla -> slug da organização no
portal), revisado manualmente. Instituições fora dessa tabela usam a correspondência automática por nome
(palavra inteira, excluindo hospitais da EBSERH) e depois por sigla; revise e acrescente-as à tabela.

Saídas:
    organizacoes.csv     todas as organizações listadas pelo portal (para conferência)
    correspondencia.csv  instituição do universo -> organização no portal e critério usado
    conjuntos.csv        conjuntos de dados, com dados_abertos=True/False (abertos ou só catalogados)
    resumo.csv           por instituição: organização, conjuntos abertos e não abertos, atualizados

Documentação da API: https://dados.gov.br/swagger-ui/index.html
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = "https://dados.gov.br/dados/api/publico"
HEADERS = {"User-Agent": "auditoria-dados-abertos-ifes/1.0 (pesquisa academica)"}


def carregar_env(caminho=".env"):
    """Lê variáveis de um arquivo .env (linhas CHAVE=valor) sem sobrescrever as já definidas."""
    p = Path(caminho)
    if not p.exists():
        return
    for linha in p.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        chave = chave.strip().removeprefix("export ").strip()
        os.environ.setdefault(chave, valor.strip().strip("'\""))


def sem_acento(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c)).lower()).strip()


def get(path, params, chave, tentativas=3):
    for i in range(tentativas):
        try:
            r = requests.get(f"{BASE}{path}", params=params, timeout=60,
                             headers={**HEADERS, "chave-api-dados-abertos": chave})
        except requests.RequestException as e:
            erro = f"{type(e).__name__}: {e}"
        else:
            if r.status_code == 200:
                return r.json()
            if r.status_code in (401, 403):
                sys.exit(f"Acesso negado ({r.status_code}). Confira a chave em DADOS_GOV_BR_CHAVE.")
            erro = f"HTTP {r.status_code}: {r.text[:200]}"
        time.sleep(2 * (i + 1))
    print(f"  falhou {path} {params}: {erro}", file=sys.stderr)
    return None


def paginar(path, params, chave, max_paginas=500):
    """A API pede 'pagina' (a partir de 1) e devolve uma lista; para quando vier vazia ou repetida."""
    itens, vistos = [], set()
    for pagina in range(1, max_paginas + 1):
        lote = get(path, {**params, "pagina": pagina}, chave)
        if isinstance(lote, dict):  # alguns endpoints embrulham a lista
            lote = lote.get("registros") or lote.get("content") or lote.get("result") or []
        if not lote:
            break
        novos = [x for x in lote if json.dumps(x, sort_keys=True) not in vistos]
        if not novos:
            break
        vistos.update(json.dumps(x, sort_keys=True) for x in novos)
        itens += novos
    return itens


EXCLUIR = re.compile(r"ebserh|hospital")


def corresponder(inst, orgs, tabela):
    """Organização do portal: tabela revisada; senão nome (palavra inteira) e, depois, sigla."""
    sigla_orig = inst["sigla"]
    if sigla_orig in tabela:
        slug = tabela[sigla_orig]
        if not slug:
            return None, "tabela: sem organização"
        org = next((o for o in orgs if o.get("nome") == slug), None)
        return (org, "tabela") if org else (None, f"tabela: slug {slug} não encontrado; revisar")
    nome = sem_acento(inst["nome"])
    sigla = sem_acento(sigla_orig)
    cands = []
    for o in orgs:
        tit = sem_acento(o.get("titulo") or o.get("nome"))
        slug = sem_acento(o.get("nome"))
        if EXCLUIR.search(tit):
            continue
        if tit == nome or re.search(rf"\b{re.escape(nome)}\b(?! d[oe] )", tit):
            cands.append((0, o))
        elif re.search(rf"\b{re.escape(sigla)}\b", f"{tit} {slug.replace('-', ' ')}"):
            cands.append((1, o))
    if not cands:
        return None, "sem_correspondencia"
    cands.sort(key=lambda x: x[0])
    melhor, criterio = cands[0][1], "nome" if cands[0][0] == 0 else "sigla"
    if len(cands) > 1 and cands[1][0] == cands[0][0]:
        return melhor, f"{criterio}; revisar ({len(cands)} candidatas)"
    return melhor, criterio


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universo", default="dados/universo.csv")
    ap.add_argument("--saida-dir", required=True)
    a = ap.parse_args()

    carregar_env()
    chave = os.environ.get("DADOS_GOV_BR_CHAVE", "").strip()
    if not chave:
        sys.exit("Defina DADOS_GOV_BR_CHAVE no arquivo .env ou no terminal (token em dados.gov.br > Minha Conta).")
    out = Path(a.saida_dir)
    out.mkdir(parents=True, exist_ok=True)
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    universo = list(csv.DictReader(open(a.universo, encoding="utf-8")))
    tabela = {}
    caminho_tabela = Path(a.universo).with_name("orgs_dados_gov_br.csv")
    if caminho_tabela.exists():
        tabela = {r["sigla"]: r["org_nome"].strip() for r in csv.DictReader(open(caminho_tabela, encoding="utf-8"))}

    print("Listando organizações do portal...")
    orgs = paginar("/organizacao", {}, chave)
    print(f"  {len(orgs)} organizações")
    campos_org = sorted({k for o in orgs for k in o})
    with open(out / "organizacoes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos_org, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(orgs)

    corresp, resumo, conjuntos = [], [], []
    for i, inst in enumerate(universo, 1):
        org, criterio = corresponder(inst, orgs, tabela)
        corresp.append({"sigla": inst["sigla"], "nome": inst["nome"], "criterio": criterio,
                        "org_id": (org or {}).get("id", ""), "org_nome": (org or {}).get("nome", ""),
                        "org_titulo": (org or {}).get("titulo", ""),
                        "org_qtd_conjuntos": (org or {}).get("qtdConjuntoDeDados", "")})
        lista = []
        if org and org.get("id"):
            for aberto in ("true", "false"):
                parte = paginar("/conjuntos-dados", {"idOrganizacao": org["id"], "dadosAbertos": aberto}, chave)
                for c in parte:
                    c["_aberto"] = aberto == "true"
                lista += parte
            for c in lista:
                conjuntos.append({
                    "sigla": inst["sigla"], "org_id": org["id"], "id": c.get("id"),
                    "dados_abertos": c["_aberto"],
                    "titulo": c.get("title"), "nome": c.get("nome"), "catalogacao": c.get("catalogacao"),
                    "ultima_alteracao_metadados": c.get("ultimaAlteracaoMetadados"),
                    "ultima_atualizacao_dados": c.get("ultimaAtualizacaoDados"),
                    "is_atualizado": c.get("isAtualizado"), "data_coleta": agora})
        datas = sorted(str(c.get("ultimaAtualizacaoDados")) for c in lista if c.get("ultimaAtualizacaoDados"))
        resumo.append({"sigla": inst["sigla"], "tipo": inst.get("tipo", ""), "situacao": inst.get("situacao", ""),
                       "tem_organizacao": bool(org), "criterio": criterio,
                       "org_qtd_conjuntos": (org or {}).get("qtdConjuntoDeDados", ""),
                       "n_conjuntos": sum(1 for c in lista if c["_aberto"]),
                       "n_conjuntos_nao_abertos": sum(1 for c in lista if not c["_aberto"]),
                       "n_atualizados": sum(1 for c in lista if c["_aberto"] and c.get("isAtualizado") is True),
                       "ultima_atualizacao_dados": datas[-1] if datas else "", "data_coleta": agora})
        print(f"[{i}/{len(universo)}] {inst['sigla']}: {criterio} - {len(lista)} conjuntos")

    for nome, linhas in (("correspondencia.csv", corresp), ("conjuntos.csv", conjuntos), ("resumo.csv", resumo)):
        if not linhas:
            continue
        with open(out / nome, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(linhas[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(linhas)
    com = sum(r["tem_organizacao"] for r in resumo)
    print(f"\nGravado em {out}/ — {com} de {len(resumo)} instituições com organização no portal; "
          f"{len(conjuntos)} conjuntos. Instituições fora de dados/orgs_dados_gov_br.csv usam correspondência "
          "automática: confira-as em correspondencia.csv e acrescente-as à tabela.")


if __name__ == "__main__":
    main()
