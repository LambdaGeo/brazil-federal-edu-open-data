#!/usr/bin/env python3
"""Descobre portais de dados abertos de instituições federais de ensino e gera alvos para a auditoria.

Entrada: um CSV do universo (--universo) com as colunas:
    sigla, nome, tipo, uf, dominio, portal_url
  - sigla é obrigatória; dominio (ex.: ufma.br) e/ou portal_url (URL já conhecida) devem estar
    preenchidos para a instituição ser sondada.
  - portal_url permite injetar URLs achadas por outros meios (dados.gov.br, CGU, busca web/IA).

O que faz, por instituição:
  1. Sonda URLs candidatas (dados.<dominio>, dadosabertos.<dominio>, /dados-abertos em www.<dominio>...).
  2. Classifica cada resposta: "ckan" (API status_show responde), "pagina_dados_abertos" (HTML com o
     termo "dados abertos"), "responde_sem_evidencia" ou "erro".
  3. Em portais CKAN, lista todos os conjuntos/recursos (package_search). Em páginas HTML, extrai links
     para CSV/JSON/XLS/XLSX/ODS da própria página.
  4. Sugere categorias por palavras-chave (docentes, discentes, cursos, projetos, grupos, monografias,
     unidades). É só sugestão: confira por amostragem humana.
  5. Gera alvos.json no formato aceito por auditar_dados_abertos.py (--alvos).

Saídas em --saida-dir: probes.csv (evidência de cada tentativa), catalogo.csv, resumo.csv, alvos.json.

ATENÇÃO: "nao_localizado" significa apenas que estes métodos não acharam nada. Não prova que a
instituição não publica. Complemente com dados.gov.br (API com token), painel da CGU e busca manual.

Dependências: pip install requests
Uso: python descobrir_portais.py --universo universo.csv --saida-dir descoberta/
"""
import argparse
import csv
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
HEADERS = {"User-Agent": "LambdaGeo-dados-abertos-audit/0.1"}

PREFIXOS_HOST = ["dados", "dadosabertos", "dados-abertos", "opendata", "portaldedados"]
CAMINHOS = ["/dados-abertos", "/dadosabertos", "/acesso-a-informacao/dados-abertos",
            "/acessoainformacao/dadosabertos"]

CATEGORIAS = {
    "docentes": r"docente|professor|servidor",
    "discentes": r"discente|aluno|estudante|matricula|ingressante|egresso|concluinte",
    "cursos": r"\bcurso",
    "projetos_pesquisa": r"projeto.*(pesquisa|extensao)|pesquisa.*projeto|iniciacao cientifica|bolsista",
    "grupos_pesquisa": r"grupo.*pesquisa",
    "monografias": r"monografia|\btcc\b|trabalho de conclusao|dissertac|\btese",
    "unidades": r"departamento|\bunidade|\bcentro\b|\bcampus",
}
FORMATOS_OK = {"csv": "csv", "json": "json", "xls": "xls", "xlsx": "xls", "ods": "ods"}
EXTENSOES = tuple("." + e for e in FORMATOS_OK)
RX_LINK = re.compile(r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.I | re.S)

PROBES = ["data_coleta", "sigla", "metodo", "url_testada", "tipo", "http_status", "url_final",
          "ssl_invalido", "erro"]
CATALOGO = ["sigla", "fonte", "portal", "pacote_id", "pacote_titulo", "recurso_id", "recurso_nome",
            "formato", "datastore_active", "url_recurso", "criado", "ultima_modificacao",
            "categorias_sugeridas", "licenca", "pacote_tem_descricao", "pacote_n_tags", "organizacao",
            "pacote_criado", "pacote_modificado", "grupos", "etiquetas"]
RESUMO = ["sigla", "nome", "tipo", "uf", "situacao", "dominio", "status_descoberta", "portal_url_melhor",
          "n_probes", "n_conjuntos_ckan", "n_recursos", "n_docentes", "n_discentes", "n_cursos",
          "observacao"]


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c)).lower()


def limpa_dominio(d):
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://", "", d)
    d = re.sub(r"^www\.", "", d)
    return d.split("/")[0]


def categorias(texto):
    t = sem_acento(texto)
    return [c for c, rx in CATEGORIAS.items() if re.search(rx, t)]


def fetch(url, params=None, timeout=10):
    """GET sem retry. Se o certificado for inválido, repete sem verificar e sinaliza."""
    ssl_invalido = False
    try:
        try:
            r = requests.get(url, params=params, timeout=timeout, headers=HEADERS)
        except requests.exceptions.SSLError:
            ssl_invalido = True
            r = requests.get(url, params=params, timeout=timeout, headers=HEADERS, verify=False)
        return r, ssl_invalido, None
    except requests.exceptions.Timeout:
        return None, ssl_invalido, "timeout"
    except requests.exceptions.RequestException as e:
        return None, ssl_invalido, f"erro_conexao: {type(e).__name__}"


def sondar(url, timeout):
    """Classifica uma URL. Retorna (evidência, html ou None)."""
    base = url.rstrip("/")
    ev = {"url_testada": url}
    r, ssl1, err = fetch(base + "/api/3/action/status_show", timeout=timeout)
    ev["ssl_invalido"] = ssl1
    if r is None:  # host inalcançável: não adianta tentar de novo
        ev.update(tipo="erro", erro=err)
        return ev, None
    ev["http_status"] = r.status_code
    try:
        if r.status_code == 200 and r.json().get("success") is True:
            ev.update(tipo="ckan", url_final=base)
            return ev, None
    except ValueError:
        pass
    r, ssl2, err = fetch(url, timeout=timeout)
    ev["ssl_invalido"] = ssl1 or ssl2
    if r is None:
        ev.update(tipo="erro", erro=err)
        return ev, None
    # sem query string: redirecionamentos anti-robô costumam embutir o IP de quem coleta
    ev.update(http_status=r.status_code, url_final=r.url.split("?")[0])
    html = r.text[:500_000] if r.status_code == 200 else ""
    if "dados abertos" in sem_acento(html):
        ev["tipo"] = "pagina_dados_abertos"
        return ev, html
    ev["tipo"] = "responde_sem_evidencia"
    return ev, None


def catalogar_ckan(sigla, base, timeout, max_pacotes):
    pacotes, total, start = [], None, 0
    while start < max_pacotes:
        r, _, _ = fetch(f"{base}/api/3/action/package_search",
                        params={"rows": 100, "start": start}, timeout=timeout * 3)
        if r is None or r.status_code != 200:
            break
        try:
            res = r.json().get("result", {})
        except ValueError:
            break
        total = res.get("count", total)
        lote = res.get("results", [])
        pacotes += lote
        start += 100
        if not lote or (total is not None and start >= total):
            break
    linhas = []
    for p in pacotes:
        tags = " ".join(t.get("name", "") for t in p.get("tags", []) if isinstance(t, dict))
        org = p.get("organization") or {}
        meta = {
            "licenca": p.get("license_id") or "",
            "pacote_tem_descricao": bool((p.get("notes") or "").strip()),
            "pacote_n_tags": len(p.get("tags") or []),
            "organizacao": org.get("title") or org.get("name") or "" if isinstance(org, dict) else "",
            "pacote_criado": p.get("metadata_created"),
            "pacote_modificado": p.get("metadata_modified"),
            # classificação da própria instituição no CKAN
            "grupos": ";".join((g.get("title") or g.get("display_name") or g.get("name") or "").strip()
                               for g in p.get("groups") or [] if isinstance(g, dict)),
            "etiquetas": ";".join((t.get("display_name") or t.get("name") or "").strip()
                                  for t in p.get("tags") or [] if isinstance(t, dict)),
        }
        for rec in p.get("resources", []):
            url = rec.get("url") or ""
            fmt = (rec.get("format") or Path(urlparse(url).path).suffix.lstrip(".")).lower()
            linhas.append({
                "sigla": sigla, "fonte": "ckan", "portal": base, "pacote_id": p.get("id"),
                "pacote_titulo": p.get("title") or p.get("name"), "recurso_id": rec.get("id"),
                "recurso_nome": rec.get("name"), "formato": fmt,
                "datastore_active": bool(rec.get("datastore_active")), "url_recurso": url,
                "criado": rec.get("created"),
                "ultima_modificacao": rec.get("last_modified") or rec.get("metadata_modified"),
                "categorias_sugeridas": ";".join(categorias(
                    f"{p.get('title', '')} {rec.get('name', '')} {tags}")),
                **meta,
            })
    return linhas, total


def catalogar_html(sigla, url_pagina, html):
    linhas = []
    for href, txt in RX_LINK.findall(html):
        if href.split("?")[0].lower().endswith(EXTENSOES):
            url = urljoin(url_pagina, href)
            texto = " ".join(re.sub(r"<[^>]+>", " ", txt).split())
            ext = Path(urlparse(url).path).suffix.lstrip(".").lower()
            linhas.append({
                "sigla": sigla, "fonte": "html", "portal": url_pagina, "pacote_id": "",
                "pacote_titulo": url_pagina, "recurso_id": "", "recurso_nome": texto, "formato": ext,
                "datastore_active": False, "url_recurso": url, "criado": "", "ultima_modificacao": "",
                "categorias_sugeridas": ";".join(categorias(f"{texto} {Path(urlparse(url).path).name}")),
                "licenca": "", "pacote_tem_descricao": "", "pacote_n_tags": "", "organizacao": "",
                "pacote_criado": "", "pacote_modificado": "", "grupos": "", "etiquetas": "",
            })
    return linhas


def descobrir(row, args):
    sigla = row["sigla"].strip()
    candidatos = []
    if (row.get("portal_url") or "").strip():
        candidatos.append(("url_informada", row["portal_url"].strip()))
    d = limpa_dominio(row.get("dominio"))
    if d:
        candidatos += [("candidato_host", f"https://{p}.{d}") for p in PREFIXOS_HOST]
        for base in (f"https://www.{d}", f"https://{d}"):
            candidatos += [("candidato_path", base + c) for c in CAMINHOS]

    probes, catalogo, mortos, vistos = [], [], set(), set()
    melhor, n_conj, fallback = None, None, None
    for metodo, url in candidatos:
        host = urlparse(url).netloc
        if url in vistos or host in mortos:
            continue
        vistos.add(url)
        ev, html = sondar(url, args.timeout)
        ev.update(sigla=sigla, metodo=metodo, data_coleta=agora())
        probes.append(ev)
        if ev["tipo"] == "erro":
            mortos.add(host)
        elif ev["tipo"] == "ckan":
            linhas, n_conj = catalogar_ckan(sigla, ev["url_final"], args.timeout, args.max_pacotes)
            catalogo, melhor = linhas, ("ckan", ev["url_final"])
            break
        elif ev["tipo"] == "pagina_dados_abertos":
            linhas = catalogar_html(sigla, ev["url_final"], html)
            if linhas:
                catalogo, melhor = linhas, ("pagina_com_links", ev["url_final"])
                break
            fallback = fallback or ("pagina_sem_links", ev["url_final"])

    status, portal = melhor or fallback or ("nao_localizado", "")
    obs = ""
    if status == "nao_localizado":
        obs = "sem domínio nem portal_url" if not candidatos else "nenhum método achou evidência"
    elif status == "pagina_sem_links":
        obs = "página sobre dados abertos sem links diretos de arquivo; revisar manualmente"
    resumo = {
        "sigla": sigla, "nome": row.get("nome", ""), "tipo": row.get("tipo", ""), "uf": row.get("uf", ""),
        "situacao": row.get("situacao", ""),
        "dominio": d, "status_descoberta": status, "portal_url_melhor": portal, "n_probes": len(probes),
        "n_conjuntos_ckan": n_conj, "n_recursos": len(catalogo),
        "n_docentes": sum("docentes" in c["categorias_sugeridas"].split(";") for c in catalogo),
        "n_discentes": sum("discentes" in c["categorias_sugeridas"].split(";") for c in catalogo),
        "n_cursos": sum("cursos" in c["categorias_sugeridas"].split(";") for c in catalogo),
        "observacao": obs,
    }
    return resumo, probes, catalogo


def escolher(cands):
    """Prefere datastore ativo, depois formato suportado, depois o mais recente."""
    return max(cands, key=lambda c: (c["datastore_active"], c["formato"] in FORMATOS_OK,
                                     c["ultima_modificacao"] or ""))


def montar_alvos(resumos, catalogo):
    insts = {}
    for res in resumos:
        if res["status_descoberta"] not in ("ckan", "pagina_com_links"):
            continue
        cat = [c for c in catalogo if c["sigla"] == res["sigla"]]
        colecoes = {}
        for nome in ("docentes", "discentes", "cursos"):
            cands = [c for c in cat if nome in c["categorias_sugeridas"].split(";")
                     and ((c["fonte"] == "ckan" and c["datastore_active"]) or c["formato"] in FORMATOS_OK)]
            if not cands:
                continue
            c = escolher(cands)
            if c["fonte"] == "ckan" and c["datastore_active"]:
                params = {"resource_id": c["recurso_id"]}
            else:
                params = {"resource": c["url_recurso"], "data_type": FORMATOS_OK[c["formato"]]}
            params["_titulo"] = f"{c['pacote_titulo']} / {c['recurso_nome']}"  # para revisão humana
            colecoes[nome] = params
        if colecoes:
            insts[res["sigla"].lower()] = {
                "consumer": "CkanConsumer" if res["status_descoberta"] == "ckan" else "FileConsumer",
                "main_url": res["portal_url_melhor"], "colecoes": colecoes}
    return {"instituicoes": insts}


def gravar_csv(caminho, campos, linhas):
    with open(caminho, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--universo", required=True, help="CSV: sigla,nome,tipo,uf,dominio,portal_url")
    ap.add_argument("--saida-dir", default="descoberta")
    ap.add_argument("--filtro", help="siglas separadas por vírgula")
    ap.add_argument("--timeout", type=int, default=10)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-pacotes", type=int, default=2000)
    args = ap.parse_args()

    with open(args.universo, newline="", encoding="utf-8-sig") as fh:
        universo = [r for r in csv.DictReader(fh) if (r.get("sigla") or "").strip()]
    if args.filtro:
        sel = {s.strip().lower() for s in args.filtro.split(",")}
        universo = [r for r in universo if r["sigla"].strip().lower() in sel]
    print(f"{len(universo)} instituições no universo")

    resumos, probes, catalogo = [], [], []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(descobrir, r, args) for r in universo]
        for n, f in enumerate(as_completed(futs), 1):
            res, pr, cat = f.result()
            resumos.append(res)
            probes += pr
            catalogo += cat
            print(f"[{n}/{len(universo)}] {res['sigla']}: {res['status_descoberta']} "
                  f"({res['n_recursos']} recursos)")

    resumos.sort(key=lambda r: r["sigla"].lower())
    out = Path(args.saida_dir)
    out.mkdir(parents=True, exist_ok=True)
    gravar_csv(out / "probes.csv", PROBES, probes)
    gravar_csv(out / "catalogo.csv", CATALOGO, catalogo)
    gravar_csv(out / "resumo.csv", RESUMO, resumos)
    alvos = montar_alvos(resumos, catalogo)
    (out / "alvos.json").write_text(json.dumps(alvos, ensure_ascii=False, indent=2), encoding="utf-8")

    cont = {}
    for r in resumos:
        cont[r["status_descoberta"]] = cont.get(r["status_descoberta"], 0) + 1
    print(f"\nGravado em {out}/")
    for k, v in sorted(cont.items()):
        print(f"  {k}: {v}")
    print(f"  alvos.json: {len(alvos['instituicoes'])} instituições com coleções sugeridas")


if __name__ == "__main__":
    main()
