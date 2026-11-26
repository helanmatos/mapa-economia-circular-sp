#!/usr/bin/env python3
"""Gera a lista de cnpj_basico que o baixa_empresas.sh usa como filtro.

    python prepara_chaves.py base1.csv base2.csv ...

O arquivo EMPRESAS da RFB tem toda empresa do país. Varrer 1,3 GB guardando
tudo encheria o disco à toa: só interessa quem já está no mapa. A chave é o
cnpj_basico (8 primeiros dígitos), que é a EMPRESA — vários estabelecimentos
(matriz e filiais) compartilham o mesmo, então a lista de chaves é menor que a
de estabelecimentos, e é assim que tem de ser.
"""
import csv
import os
import sys

SAIDA_DIR = 'saida_empresas_{data}'
SAIDA = 'chaves_cnpj_basico.txt'


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    entradas = sys.argv[1:]
    for e in entradas:
        if not os.path.exists(e):
            sys.exit(f'ERRO: não encontrei {e}')

    # A data sai do nome do arquivo, para a pasta de saída do download casar com
    # a edição usada — misturar edições aqui seria silencioso. Arquivo SEM data
    # no nome é aceito (empresas_sp_circular.csv, a base em uso, é assim); o que
    # não se aceita é DUAS datas diferentes, que seria misturar edições.
    datas = set()
    for e in entradas:
        d = ''.join(c for c in os.path.basename(e) if c.isdigit())[-8:]
        if len(d) == 8:
            datas.add(d)
    if len(datas) != 1:
        sys.exit(f'ERRO: esperava uma única edição nos nomes, achei {sorted(datas) or "nenhuma"}')
    data = next(iter(datas))

    linhas = []
    for e in entradas:
        parte = list(csv.DictReader(open(e, encoding='utf-8')))
        print(f'  {os.path.basename(e)}: {len(parte):,} estabelecimentos'.replace(',', '.'))
        linhas.extend(parte)
    chaves = sorted({r['cnpj_basico'] for r in linhas})

    pasta = SAIDA_DIR.format(data=data)
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, SAIDA)
    with open(destino, 'w', encoding='utf-8') as f:
        f.write('\n'.join(chaves) + '\n')

    print(f'{len(linhas):,} estabelecimentos -> {len(chaves):,} empresas distintas'
          .replace(',', '.'))
    print(f'-> {destino}')
    print(f'\nagora: ./baixa_empresas.sh {data[:4]}-{data[4:6]}-{data[6:]}')


if __name__ == '__main__':
    main()
