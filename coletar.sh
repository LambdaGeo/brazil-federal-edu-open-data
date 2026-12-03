#!/usr/bin/env bash
# Executa uma rodada completa de coleta e grava tudo em resultados/<data>/.
# Uso: ./coletar.sh            (data de hoje)
#      ./coletar.sh 2026-12-08 (rótulo explícito)
set -euo pipefail
trap 'echo "ERRO: o comando da linha $LINENO falhou (código $?)." >&2' ERR
cd "$(dirname "$0")"

# Python: o do ambiente virtual ativo; senão python3 (Linux) ou python (Windows)
if command -v python >/dev/null 2>&1; then PY=python
elif command -v python3 >/dev/null 2>&1; then PY=python3
else echo "ERRO: Python não encontrado. Instale o Python 3 ou ative o ambiente virtual (.venv)." >&2; exit 1
fi
if ! "$PY" -c "import pandas, requests" 2>/dev/null; then
  echo "ERRO: faltam bibliotecas. Ative o ambiente virtual (source .venv/bin/activate) ou rode:" >&2
  echo "      $PY -m pip install -r requirements.txt" >&2
  exit 1
fi

# UTF-8 em todos os scripts Python (no Windows/Git Bash a saída por pipe usaria a codificação antiga)
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

# variáveis locais (ex.: DADOS_GOV_BR_CHAVE) — o .env não vai para o repositório
if [ -f .env ]; then
  set -a; . ./.env; set +a
fi

DATA="${1:-$(date +%F)}"
OUT="resultados/$DATA"
mkdir -p "$OUT/logs"

{
  echo "data_coleta: ${DATA:0:10}"
  echo "inicio_utc: $(date -u +%FT%TZ)"
  echo "python: $("$PY" --version 2>&1)"
  echo "commit: $(git rev-parse --short HEAD 2>/dev/null || echo 'sem git')"
  "$PY" -m pip freeze 2>/dev/null | grep -iE '^(pandas|requests|openpyxl|odfpy|tabulate)==' || true
} > "$OUT/ambiente.txt"

echo "[1/4] Auditoria dos 121 recursos usados em 2023"
"$PY" src/auditar_dados_abertos.py --saida "$OUT/auditoria_$DATA.csv" 2>&1 | tee "$OUT/logs/audit.log"

echo "[2/4] Descoberta de portais nas instituições do universo"
"$PY" src/descobrir_portais.py --universo dados/universo.csv --saida-dir "$OUT/descoberta" 2>&1 | tee "$OUT/logs/desc.log"

echo "[3/4] Auditoria dos recursos descobertos"
"$PY" src/auditar_dados_abertos.py --alvos "$OUT/descoberta/alvos.json" \
  --saida "$OUT/auditoria_novas_$DATA.csv" 2>&1 | tee "$OUT/logs/audit_novas.log"

if [ -n "${DADOS_GOV_BR_CHAVE:-}" ]; then
  echo "[extra] Portal Brasileiro de Dados Abertos (dados.gov.br)"
  "$PY" src/coletar_dados_gov_br.py --universo dados/universo.csv --saida-dir "$OUT/dados_gov_br" 2>&1 \
    | tee "$OUT/logs/dados_gov_br.log"
else
  echo "[extra] dados.gov.br ignorado: defina DADOS_GOV_BR_CHAVE para incluir"
fi

echo "[4/4] Tabelas do artigo"
"$PY" src/gerar_resultados.py --auditoria "$OUT/auditoria_$DATA.csv" \
  --novas "$OUT/auditoria_novas_$DATA.csv" --resumo "$OUT/descoberta/resumo.csv" \
  --saida "$OUT/tabelas_artigo.md" > /dev/null
"$PY" src/diagnostico.py --rodada "$OUT" --saida "$OUT/diagnostico" --referencia "${DATA:0:10}" > /dev/null

echo "fim_utc: $(date -u +%FT%TZ)" >> "$OUT/ambiente.txt"
echo "Concluído: $OUT"
