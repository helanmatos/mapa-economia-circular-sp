#!/usr/bin/env python3
"""
Monta a base de estabelecimentos a partir dos CSVs já filtrados pelo
atualiza_cnpj.sh e compara com a base em uso.

    python merge_cnpj.py 20260914

Escreve empresas_sp_circular_<data>.csv e imprime o diff contra
empresas_sp_circular.csv — quantos entraram, quantos saíram, e o efeito por
região administrativa. A base em uso NÃO é sobrescrita: a troca é um passo
manual, depois de olhar o diff.

POR QUE COMPARAR ANTES DE TROCAR
--------------------------------
Três documentos deste projeto já saíram com três contagens diferentes de
estabelecimentos porque a base mudou sem que o diff fosse olhado. Trocar a base
muda todo o resto — índice de maturidade, mapa, documentos — então o diff vem
primeiro.
"""
import csv
import glob
import os
import sys

import duckdb

MUNICCSV = 'dados_rf/*MUNICCSV'
ATUAL = 'empresas_sp_circular.csv'

COLS = [
    'cnpj_basico', 'cnpj_ordem', 'cnpj_dv', 'matriz_filial', 'nome_fantasia',
    'situacao_cadastral', 'data_situacao', 'motivo_situacao', 'cidade_exterior', 'pais',
    'data_inicio', 'cnae_principal', 'cnae_secundaria', 'tipo_logradouro', 'logradouro',
    'numero', 'complemento', 'bairro', 'cep', 'uf', 'municipio', 'ddd1', 'tel1', 'ddd2',
    'tel2', 'ddd_fax', 'fax', 'email', 'situacao_especial', 'data_situacao_especial',
]
SCHEMA = '{' + ', '.join(f"'{c}': 'VARCHAR'" for c in COLS) + '}'


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = sys.argv[1]
    pasta = f'saida_partes_{data}'
    arquivos = sorted(f for f in glob.glob(f'{pasta}/filtrado_*.csv')
                      if os.path.getsize(f) > 0)
    if not arquivos:
        sys.exit(f'ERRO: nenhum filtrado_*.csv em {pasta}/')
    print(f'  {len(arquivos)} partes: {", ".join(os.path.basename(a) for a in arquivos)}')

    munic = glob.glob(MUNICCSV)
    if not munic:
        sys.exit('ERRO: arquivo de municípios (*MUNICCSV) não encontrado em dados_rf/')

    lista = '[' + ', '.join(f"'{a}'" for a in arquivos) + ']'
    saida = f'empresas_sp_circular_{data}.csv'
    duckdb.sql(f"""
    COPY (
        SELECT e.cnpj_basico, e.cnpj_ordem, e.cnpj_dv,
               e.cnpj_basico || e.cnpj_ordem || e.cnpj_dv AS cnpj,
               e.nome_fantasia, e.cnae_principal,
               e.tipo_logradouro, e.logradouro, e.numero, e.complemento,
               e.bairro, e.cep, e.uf, m.nome AS municipio, e.ddd1, e.tel1, e.email
        FROM read_csv({lista}, delim=';', header=false, quote='"',
                      encoding='utf-8', columns={SCHEMA}, store_rejects=true) e
        LEFT JOIN read_csv('{munic[0]}', delim=';', header=false, quote='"',
                      encoding='latin-1',
                      columns={{'codigo':'VARCHAR','nome':'VARCHAR'}},
                      store_rejects=true) m
               ON e.municipio = m.codigo
        ORDER BY m.nome, e.cnae_principal
    ) TO '{saida}' (HEADER, DELIMITER ',')
    """)
    n = duckdb.sql(f"SELECT count(*) FROM read_csv('{saida}', header=true)").fetchone()[0]
    print(f'  {n:,} estabelecimentos -> {saida}')

    # CONFERENCIA OBRIGATORIA. Este arquivo usava ignore_errors=true, o mesmo
    # flag que fez a extracao de junho descartar 38% das linhas em silencio e a
    # base publicada sair com 10.509 de 15.371. Agora e store_rejects, que
    # registra o descartado numa tabela em vez de sumir com ele — e a soma das
    # linhas de entrada tem de bater com a saida, senao nao ha merge nenhum.
    entrada = sum(sum(1 for _ in open(a_, encoding='utf-8')) for a_ in arquivos)
    rejeitadas = duckdb.sql(
        "SELECT count(*) FROM reject_errors").fetchone()[0] if duckdb.sql(
        "SELECT count(*) FROM duckdb_tables() WHERE table_name='reject_errors'"
    ).fetchone()[0] else 0
    if n != entrada:
        print(f'  ATENCAO: entrada {entrada:,} != saida {n:,} '
              f'(diferenca {entrada - n:+,}, rejeicoes registradas: {rejeitadas})')
        if rejeitadas:
            for linha, col, erro in duckdb.sql(
                    'SELECT line, column_name, error_message FROM reject_errors LIMIT 5'
            ).fetchall():
                print(f'      linha {linha} coluna {col}: {str(erro)[:90]}')
        sys.exit('  ABORTADO: o merge perdeu linhas. Corrija antes de usar esta base.')
    print(f'  conferencia: {entrada:,} linhas de entrada = {n:,} de saida')

    if not os.path.exists(ATUAL):
        print('  (base atual ausente: sem diff)')
        return 0

    d = duckdb.sql(f"""
        WITH nova AS (SELECT cnpj, municipio, cnae_principal FROM read_csv('{saida}', header=true)),
             velha AS (SELECT cnpj, municipio, cnae_principal FROM read_csv('{ATUAL}', header=true))
        SELECT (SELECT count(*) FROM velha) AS antes,
               (SELECT count(*) FROM nova) AS depois,
               (SELECT count(*) FROM nova WHERE cnpj NOT IN (SELECT cnpj FROM velha)) AS entraram,
               (SELECT count(*) FROM velha WHERE cnpj NOT IN (SELECT cnpj FROM nova)) AS sairam
    """).fetchone()
    antes, depois, entraram, sairam = d
    print(f'\n  --- DIFF contra {ATUAL} ---')
    print(f'  antes:    {antes:,}')
    print(f'  depois:   {depois:,}  ({depois - antes:+,}  {(depois - antes) / antes:+.2%})')
    print(f'  entraram: {entraram:,}')
    print(f'  saíram:   {sairam:,}')
    print(f'  (entraram - saíram = {entraram - sairam:+,}, '
          f'tem de bater com a variação acima)')

    print('\n  --- municípios com maior variação ---')
    for mun, a, b_ in duckdb.sql(f"""
        WITH nova AS (SELECT municipio, count(*) n FROM read_csv('{saida}', header=true) GROUP BY 1),
             velha AS (SELECT municipio, count(*) n FROM read_csv('{ATUAL}', header=true) GROUP BY 1)
        SELECT coalesce(nova.municipio, velha.municipio),
               coalesce(velha.n, 0), coalesce(nova.n, 0)
        FROM nova FULL OUTER JOIN velha ON nova.municipio = velha.municipio
        ORDER BY abs(coalesce(nova.n,0) - coalesce(velha.n,0)) DESC LIMIT 10
    """).fetchall():
        print(f'    {str(mun)[:34]:36s} {a:5d} -> {b_:5d}  ({b_ - a:+d})')

    print(f'\n  A base em uso NÃO foi trocada. Para trocar:')
    print(f'    cp {ATUAL} empresas_sp_circular_anterior.csv && cp {saida} {ATUAL}')
    print('  e então: enriquece.py -> geocodifica.py -> geocodifica_cep.py -> gerar_app.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
