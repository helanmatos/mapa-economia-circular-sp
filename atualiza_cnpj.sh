#!/bin/bash
# Atualiza a base de estabelecimentos do CNPJ (RFB) para uma data de referência.
#
# STREAMING: o arquivo descompactado nunca toca o disco. O run_pipeline.sh grava
# o .ESTABELE e depois o .utf8, o que para a parte 0 desta edição (2,1 GB de zip)
# passaria de 20 GB de pico — mais do que havia livre na máquina. Em streaming
# (unzip -p | tr | iconv | awk) o pico é só o zip, e o awk corta de ~60 milhões
# de linhas para alguns milhares ANTES de qualquer coisa ser gravada.
#
# O filtro vive em filtra_estabelecimentos.py: UF=SP, situação 02 (ativa) e os 10
# CNAEs de resíduos — o mesmo critério do extrai.py.
#
# NÃO USE awk AQUI. A primeira versão deste script filtrava com `awk -F';'`, que
# não é um parser de CSV: 1,98% dos registros têm ';' dentro de um campo citado
# (o 'complemento'), a linha desalinha e o registro é descartado em silêncio. O
# awk do macOS não tem FPAT, então não há conserto possível no awk.
#
# TRÊS PROTEÇÕES, todas por erro que já aconteceu aqui:
#  1. LOCK. Duas execuções simultâneas baixaram o mesmo zip para o mesmo arquivo
#     e produziram zips corrompidos ("extra bytes at beginning"). Uma por vez.
#  2. TAMANHO EXATO. A condição era "baixou pelo menos o esperado", e um arquivo
#     INFLADO por 'curl -C -' retomando o que já estava completo passava nela.
#  3. TESTE DO ZIP antes de processar. Zip inválido agora é apagado e rebaixado
#     do zero, sem -C, em vez de seguir com dado pela metade.
set -uo pipefail

DATA="${1:-2026-09-14}"
BASE="/Users/helan/Documents/Claudinho/projetos/senac"
DADOS="$BASE/dados_rf"
OUT="$BASE/saida_partes_${DATA//-/}"
URLBASE="https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos/$DATA"
LOCK="$DADOS/.atualiza_cnpj.lock"

mkdir -p "$OUT" "$DADOS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "ERRO: já existe uma execução em curso (trava em $LOCK)."
  echo "Se tiver certeza de que não há, apague a pasta da trava e rode de novo."
  exit 1
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

cd "$DADOS" || exit 1
log(){ echo "[$(date '+%H:%M:%S')] $*"; }

for i in $(seq 0 9); do
  zip="Estabelecimentos$i.zip"
  filtrado="$OUT/filtrado_$i.csv"
  [ -s "$filtrado" ] && { log "parte $i: já filtrada -> pulando"; continue; }

  exp=$(curl -sIL "$URLBASE/$zip" | grep -i '^content-length' | tail -1 | tr -dc '0-9')
  [ -z "$exp" ] && { log "parte $i: sem content-length -> pula"; continue; }
  log "parte $i: baixando (~$((exp/1048576)) MB)"

  ok=0
  for try in $(seq 1 5); do
    # a partir da 2ª tentativa começa do zero: retomar um arquivo que já pode
    # estar corrompido é o que gerou os zips inválidos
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
      | "$BASE/.venv/bin/python" "$BASE/filtra_estabelecimentos.py" > "$filtrado.tmp"; then
    log "parte $i: ERRO no streaming -> descarta"
    rm -f "$filtrado.tmp" "$zip"
    continue
  fi
  mv "$filtrado.tmp" "$filtrado"
  rm -f "$zip"
  log "parte $i: $(wc -l < "$filtrado" | tr -d ' ') linhas -> $(basename "$filtrado")"
done

log "CONCLUIDO: filtrados em $OUT"
