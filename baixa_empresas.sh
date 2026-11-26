#!/bin/bash
# Baixa e filtra o arquivo EMPRESAS do CNPJ (RFB) para os CNPJs que já estão
# na base do mapa. Mesma estratégia de streaming e as mesmas três proteções do
# atualiza_cnpj.sh — lock, tamanho exato e teste do zip — pelos mesmos motivos
# (ver o cabeçalho daquele script; os três erros já aconteceram aqui).
#
# São ~1,3 GB contra os ~5 GB dos estabelecimentos, e o filtro é por chave, não
# por conteúdo: só passa quem já está no mapa.
set -uo pipefail

DATA="${1:-2026-09-14}"
BASE="/Users/helan/Documents/Claudinho/projetos/senac"
DADOS="$BASE/dados_rf"
OUT="$BASE/saida_empresas_${DATA//-/}"
CHAVES="$OUT/chaves_cnpj_basico.txt"
URLBASE="https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos/$DATA"
LOCK="$DADOS/.baixa_empresas.lock"

mkdir -p "$OUT" "$DADOS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "ERRO: já existe uma execução em curso (trava em $LOCK)."
  exit 1
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

log(){ echo "[$(date '+%H:%M:%S')] $*"; }

if [ ! -s "$CHAVES" ]; then
  log "ERRO: lista de chaves ausente em $CHAVES"
  log "Gere antes com: python -c \"...\" (ver prepara_chaves no README do passo)"
  exit 1
fi
log "chaves: $(wc -l < "$CHAVES" | tr -d ' ') cnpj_basico"

cd "$DADOS" || exit 1
for i in $(seq 0 9); do
  zip="Empresas$i.zip"
  filtrado="$OUT/empresas_$i.csv"
  [ -s "$filtrado" ] && { log "parte $i: já filtrada -> pulando"; continue; }

  exp=$(curl -sIL "$URLBASE/$zip" | grep -i '^content-length' | tail -1 | tr -dc '0-9')
  [ -z "$exp" ] && { log "parte $i: sem content-length -> pula"; continue; }
  log "parte $i: baixando (~$((exp/1048576)) MB)"

  ok=0
  for try in $(seq 1 5); do
    [ "$try" -gt 1 ] && rm -f "$zip"
    curl -sL --retry 5 --retry-delay 5 -C - "$URLBASE/$zip" -o "$zip"
    got=$(stat -f%z "$zip" 2>/dev/null || echo 0)
    if [ "$got" -ne "$exp" ]; then
      log "parte $i: tamanho $got != esperado $exp -> tentativa $try"
      continue
    fi
    if ! unzip -t "$zip" > /dev/null 2>&1; then
      log "parte $i: zip não passa no teste de integridade -> tentativa $try"
      continue
    fi
    ok=1; break
  done
  [ "$ok" -ne 1 ] && { log "parte $i: FALHA -> pula"; rm -f "$zip"; continue; }

  log "parte $i: filtrando em streaming"
  if ! unzip -p "$zip" | tr -d '\000' | iconv -f ISO-8859-1 -t UTF-8 \
      | "$BASE/.venv/bin/python" "$BASE/extrai_empresas.py" "$CHAVES" > "$filtrado.tmp"; then
    log "parte $i: ERRO no streaming -> descarta"
    rm -f "$filtrado.tmp" "$zip"
    continue
  fi
  mv "$filtrado.tmp" "$filtrado"
  rm -f "$zip"
  log "parte $i: $(wc -l < "$filtrado" | tr -d ' ') linhas"
done

log "CONCLUIDO: filtrados em $OUT"
