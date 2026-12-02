"""Executa uma rodada completa de coleta (equivalente ao coletar.sh, para Windows, Linux e macOS).

Uso:
    python coletar.py              # rótulo = data de hoje (AAAA-MM-DD)
    python coletar.py 2026-12-08   # rótulo explícito

Grava tudo em resultados/<rótulo>/. Se existir um arquivo .env na raiz (ex.: DADOS_GOV_BR_CHAVE=...), ele é
lido e a etapa do dados.gov.br é incluída.
"""
import os
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def carregar_env():
    env = RAIZ / ".env"
    if not env.exists():
        return
    for linha in env.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            chave, valor = linha.split("=", 1)
            chave = chave.strip().removeprefix("export ").strip()
            os.environ.setdefault(chave, valor.strip().strip("'\""))


def agora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def etapa(titulo, args, log):
    """Roda um script, mostra a saída na tela e grava no log (como o tee)."""
    print(titulo, flush=True)
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    with open(log, "w", encoding="utf-8") as fh:
        proc = subprocess.Popen([sys.executable, *args], cwd=RAIZ, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for linha in proc.stdout:
            print(linha, end="", flush=True)
            fh.write(linha)
        if proc.wait() != 0:
            sys.exit(f"Falhou: {' '.join(args)} (veja {log})")


def main():
    try:  # acentos no console do Windows
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    carregar_env()
    rotulo = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    out = Path("resultados") / rotulo
    (RAIZ / out / "logs").mkdir(parents=True, exist_ok=True)
    logs = RAIZ / out / "logs"

    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True)
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    versoes = [l for l in freeze.splitlines()
               if l.lower().split("==")[0] in {"pandas", "requests", "openpyxl", "odfpy", "tabulate"}]
    ambiente = RAIZ / out / "ambiente.txt"
    ambiente.write_text("\n".join([
        f"data_coleta: {rotulo[:10]}", f"inicio_utc: {agora()}", f"python: Python {sys.version.split()[0]}",
        f"sistema: {sys.platform}", f"commit: {commit.stdout.strip() or 'sem git'}", *versoes]) + "\n",
        encoding="utf-8")

    etapa("[1/4] Auditoria dos 121 recursos usados em 2023",
          ["src/auditar_dados_abertos.py", "--saida", str(out / f"auditoria_{rotulo}.csv")], logs / "audit.log")
    etapa("[2/4] Descoberta de portais nas instituições do universo",
          ["src/descobrir_portais.py", "--universo", "dados/universo.csv", "--saida-dir", str(out / "descoberta")],
          logs / "desc.log")
    etapa("[3/4] Auditoria dos recursos descobertos",
          ["src/auditar_dados_abertos.py", "--alvos", str(out / "descoberta" / "alvos.json"),
           "--saida", str(out / f"auditoria_novas_{rotulo}.csv")], logs / "audit_novas.log")
    if os.environ.get("DADOS_GOV_BR_CHAVE", "").strip():
        etapa("[extra] Portal Brasileiro de Dados Abertos (dados.gov.br)",
              ["src/coletar_dados_gov_br.py", "--universo", "dados/universo.csv",
               "--saida-dir", str(out / "dados_gov_br")], logs / "dados_gov_br.log")
    else:
        print("[extra] dados.gov.br ignorado: crie o arquivo .env com DADOS_GOV_BR_CHAVE para incluir")
    etapa("[4/4] Tabelas do artigo",
          ["src/gerar_resultados.py", "--auditoria", str(out / f"auditoria_{rotulo}.csv"),
           "--novas", str(out / f"auditoria_novas_{rotulo}.csv"), "--resumo", str(out / "descoberta" / "resumo.csv"),
           "--saida", str(out / "tabelas_artigo.md")], logs / "tabelas.log")
    etapa("      Diagnóstico",
          ["src/diagnostico.py", "--rodada", str(out), "--saida", str(out / "diagnostico"),
           "--referencia", rotulo[:10]], logs / "diagnostico.log")

    with open(ambiente, "a", encoding="utf-8") as fh:
        fh.write(f"fim_utc: {agora()}\n")
    print(f"Concluído: {out}")


if __name__ == "__main__":
    main()
