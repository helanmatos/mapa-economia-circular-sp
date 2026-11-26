#!/usr/bin/env python3
"""
Filtra o arquivo de ESTABELECIMENTOS da RFB lendo de stdin e escrevendo em stdout.
Critério: UF=SP, situação cadastral 02 (ativa) e CNAE principal na lista de resíduos.

POR QUE NÃO É UM awk
--------------------
A primeira versão deste filtro era `awk -F';'`, e isso NÃO é um parser de CSV:
campos de texto livre anteriores à coluna de UF contêm ponto-e-vírgula dentro de
aspas — o campo `complemento`, sobretudo. O awk corta no ';' de dentro do campo,
a linha desalinha, o teste de UF cai na coluna errada e o registro é descartado
em silêncio.

Medido na base de junho com parser quote-aware: 208 de 10.509 registros (1,98%)
têm ';' dentro de campo. Na saída do awk: ZERO, onde deveriam estar ~298. O
risco relativo de um registro com ';' sumir era 13,9x o de um registro limpo, e
isso já tinha custado um nível de maturidade a Santo Expedito.

O awk do macOS não é o GNU awk e não tem FPAT, então não dava para consertar o
awk — daí o parser em Python, que é quote-aware por construção.

A saída é re-serializada com todos os campos entre aspas, para que o leitor
seguinte receba CSV bem formado independentemente do que havia na entrada.
"""
import csv
import sys

# Fonte unica da lista, compartilhada com o enriquecimento e os documentos.
# Ate 20/11/2026 eram 10 CNAEs escritos aqui; a lista foi ampliada para 29 em
# 21/11 para alcancar Reuso, Remanufatura e Logistica reversa — ver o porque em
# cnaes_circulares.py, que tambem traz a categoria ISO de cada codigo.
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cnaes_circulares import TODOS as CNAES
I_SITUACAO, I_CNAE, I_UF = 5, 11, 19   # 0-based: colunas 6, 12 e 20
COLUNAS = 30


def main():
    csv.field_size_limit(10 ** 7)
    leitor = csv.reader(sys.stdin, delimiter=';', quotechar='"')
    escritor = csv.writer(sys.stdout, delimiter=';', quotechar='"',
                          quoting=csv.QUOTE_ALL, lineterminator='\n')
    lidas = passaram = curtas = 0
    for campos in leitor:
        lidas += 1
        if len(campos) < COLUNAS:
            # linha que não tem as 30 colunas: contamos e seguimos, mas o total
            # é impresso no fim para que uma eventual avalanche não passe calada
            curtas += 1
            continue
        if (campos[I_UF] == 'SP' and campos[I_SITUACAO] == '02'
                and campos[I_CNAE] in CNAES):
            escritor.writerow(campos[:COLUNAS])
            passaram += 1
    print(f'    lidas={lidas} passaram={passaram} linhas_curtas={curtas}',
          file=sys.stderr)


if __name__ == '__main__':
    main()
