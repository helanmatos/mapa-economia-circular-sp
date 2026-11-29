#!/usr/bin/env python3
"""Monta a base da AMPLIAÇÃO (reuso, remanufatura e logística reversa).

    python monta_ampliacao.py 20260914

POR QUE UM ARQUIVO SEPARADO, E NÃO MAIS LINHAS NO empresas_sp_circular.csv
--------------------------------------------------------------------------
Todo número publicado deste projeto — 15.371 na base, 15.365 no mapa, o índice
de maturidade, a distribuição por RA, os KPIs — é contado a partir de
empresas_sp_circular.csv. Jogar 68 mil linhas lá dentro mudaria TODOS eles de
uma vez, em silêncio, e este projeto já pagou caro por número que mudou sem
ninguém perceber (a base publicada saiu com 10.509 de 15.371 por causa de um
flag de leitura).

Então a ampliação vive em arquivo próprio. O que já foi revisado continua
valendo sem reauditoria, e o que é novo é contado à parte, explicitamente.

A separação também é conceitual: o índice de maturidade mede a CADEIA DE
RESÍDUO SÓLIDO (coleta, reciclagem, tratamento, orgânicos). Uma sapataria é
economia circular, mas não é infraestrutura de resíduo e não deve entrar nessa
conta. (O exemplo era oficina de bicicleta até 26/11/2026, quando o grupo saiu
do recorte — ver cnaes_circulares.py.)

SAÍDA
  empresas_sp_ampliacao_<data>.csv — mesmo schema do empresas_sp_circular.csv,
  mais a coluna `camada` (reuso / remanufatura / logistica_reversa), que é o
  que o app usa para separar o que entra no mapa principal do que fica em tema
  próprio.
"""
import csv
import glob
import os
import sys

import duckdb

from cnaes_circulares import AMPLIACAO, CATEGORIA, EXCLUIDOS, RESIDUOS

MUNICCSV = 'dados_rf/*MUNICCSV'

COLS = [
    'cnpj_basico', 'cnpj_ordem', 'cnpj_dv', 'matriz_filial', 'nome_fantasia',
    'situacao_cadastral', 'data_situacao', 'motivo_situacao', 'cidade_exterior', 'pais',
    'data_inicio', 'cnae_principal', 'cnae_secundaria', 'tipo_logradouro', 'logradouro',
    'numero', 'complemento', 'bairro', 'cep', 'uf', 'municipio', 'ddd1', 'tel1', 'ddd2',
    'tel2', 'ddd_fax', 'fax', 'email', 'situacao_especial', 'data_situacao_especial',
]
SCHEMA = '{' + ', '.join(f"'{c}': 'VARCHAR'" for c in COLS) + '}'

# nome da camada por categoria ISO, para o app não ter de normalizar acento
CAMADA = {
    'Reuso': 'reuso',
    'Remanufatura': 'remanufatura',
    'Logística reversa': 'logistica_reversa',
}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = sys.argv[1]
    pasta = f'saida_partes_{data}'
    arquivos = sorted(f for f in glob.glob(f'{pasta}/filtrado_*.csv')
                      if os.path.getsize(f) > 0)
    if not arquivos:
        sys.exit(f'ERRO: nenhum filtrado_*.csv em {pasta}/')

    munic = glob.glob(MUNICCSV)
    if not munic:
        sys.exit('ERRO: arquivo de municípios (*MUNICCSV) não encontrado')

    lista = '[' + ', '.join(f"'{a}'" for a in arquivos) + ']'
    saida = f'empresas_sp_ampliacao_{data}.csv'

    # Os arquivos filtrados foram gerados ANTES de o 9511-8/00 ser excluído, e
    # por isso ainda o contêm. Reextrair só para tirá-lo custaria mais 40
    # minutos de download; é mais barato filtrar aqui. Se um dia a lista mudar
    # de novo, este filtro continua correto porque lê a mesma fonte.
    ativos = ', '.join(f"'{c}'" for c in sorted(AMPLIACAO))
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
        WHERE e.cnae_principal IN ({ativos})
        ORDER BY m.nome, e.cnae_principal
    ) TO '{saida}.tmp' (HEADER, DELIMITER ',')
    """)

    # acrescenta a coluna de camada
    linhas = list(csv.DictReader(open(f'{saida}.tmp', encoding='utf-8')))
    campos = list(linhas[0].keys()) + ['camada', 'categoria_iso'] if linhas else []
    with open(saida, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for r in linhas:
            cat = CATEGORIA[r['cnae_principal']]
            r['categoria_iso'] = cat
            r['camada'] = CAMADA[cat]
            w.writerow(r)
    os.remove(f'{saida}.tmp')

    # ---------------------------------------------------------- conferências
    por_cnae = {}
    for r in linhas:
        por_cnae[r['cnae_principal']] = por_cnae.get(r['cnae_principal'], 0) + 1

    print(f'  {len(linhas):,} estabelecimentos -> {saida}'.replace(',', '.'))

    vazou = sorted(set(por_cnae) - set(AMPLIACAO))
    if vazou:
        sys.exit(f'  ABORTADO: CNAE fora da ampliação na saída: {vazou}')
    residuo = sorted(set(por_cnae) & set(RESIDUOS))
    if residuo:
        sys.exit(f'  ABORTADO: CNAE de resíduo vazou para a ampliação: {residuo}')
    excluido = sorted(set(por_cnae) & set(EXCLUIDOS))
    if excluido:
        sys.exit(f'  ABORTADO: CNAE excluído de propósito está na saída: {excluido}')
    print(f'  conferência: {len(por_cnae)} CNAEs, todos da ampliação, '
          f'nenhum de resíduo, nenhum excluído')

    por_camada = {}
    for r in linhas:
        por_camada[r['categoria_iso']] = por_camada.get(r['categoria_iso'], 0) + 1
    print('\n  por categoria da ISO 59000:')
    for k, v in sorted(por_camada.items(), key=lambda x: -x[1]):
        print(f'    {k:<22}{v:>8,}'.replace(',', '.'))

    print('\n  entram no mapa principal (logística reversa + remanufatura): '
          f"{por_camada.get('Logística reversa', 0) + por_camada.get('Remanufatura', 0):,}"
          .replace(',', '.'))
    print(f"  tema próprio (reuso e reparo): {por_camada.get('Reuso', 0):,}"
          .replace(',', '.'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
