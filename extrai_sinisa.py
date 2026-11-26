#!/usr/bin/env python3
"""
Extrai do SINISA (Sistema Nacional de Informações em Saneamento Básico,
sucessor do SNIS, Ministério das Cidades) os indicadores municipais de manejo
de resíduos sólidos do ano de referência 2024, para os municípios de São Paulo.

Fonte: dados_fontes/SINISA_RESIDUOS_planilhas_2024/SINISA_RESIDUOS_Indicadores_2024.xlsx
Saída: sinisa_residuos.csv

O QUE ESTA FONTE ACRESCENTA
---------------------------
O índice de maturidade do mapa é construído a partir dos CNAEs da Receita: ele
mede a presença de INFRAESTRUTURA EMPRESARIAL no município. O SINISA mede coisa
diferente e complementar — o SERVIÇO PÚBLICO municipal: quanto da população tem
coleta, quanto tem coleta seletiva, quanto do resíduo coletado volta como
material, e quanto ainda vai para disposição inadequada. Um município pode ter
empresa de reciclagem e não ter coleta seletiva, e vice-versa.

CASAMENTO POR CÓDIGO IBGE
-------------------------
O join é pelo código do IBGE, não pelo nome. A planilha grafa "Alta Floresta D
Oeste" sem apóstrofo e "Embu-Guaçu" com hífen; casar por nome aqui repetiria o
erro que deixou 105 das 239 usinas de energia fora do índice. O nome entra só
para conferência.

CAMPO VAZIO NÃO É ZERO
----------------------
A planilha usa '—' para "não se aplica" e 'null' para município que não
respondeu. Os dois viram campo VAZIO no CSV, nunca 0: um município que não
respondeu não é um município com recuperação zero. Quem consome precisa saber a
diferença, e por isso gravamos também se o município respondeu ao módulo.
"""
import csv
import sys

import openpyxl

FONTE = ('dados_fontes/SINISA_RESIDUOS_planilhas_2024/'
         'SINISA_RESIDUOS_Indicadores_2024.xlsx')
SAIDA = 'sinisa_residuos.csv'
MUNICIPIOS_SP = 645

# Indicadores escolhidos, na ordem em que entram no CSV. Os de recuperação e
# coleta seletiva são os que dizem algo sobre circularidade; os de composição
# por material conversam com as camadas de material já existentes no mapa.
INDICADORES = {
    'IRS0001': 'cobertura_coleta_pct',
    'IRS0005': 'cobertura_coleta_seletiva_pct',
    'IRS3001': 'desempenho_coleta_seletiva_pct',
    'IRS3002': 'disposicao_inadequada_pct',
    'IRS3010': 'recuperacao_total_pct',
    'IRS3011': 'recuperacao_secos_pct',
    'IRS3012': 'recuperacao_organicos_pct',
    'IRS1004': 'massa_per_capita_kg_hab_dia',
    'IRS1007': 'massa_seletiva_kg_hab_ano',
    'IRS1003': 'pevs_por_mil_hab',
    'IFR0005': 'catadores_organizados_por_mil_hab',
    'IRS3006': 'recup_papel_pct',
    'IRS3007': 'recup_plastico_pct',
    'IRS3008': 'recup_metal_pct',
    'IRS3009': 'recup_vidro_pct',
}

# A planilha tem três linhas de cabeçalho: código, descrição e unidade.
LINHA_CODIGO, LINHA_DESCRICAO, LINHA_UNIDADE = 11, 12, 13


def valor(x):
    """Devolve número, ou '' quando o campo não é um dado.

    '—' é "não se aplica" e 'null' é "não respondeu". Nenhum dos dois é zero.
    """
    if x is None or x in ('—', '-', 'null', ''):
        return ''
    try:
        return float(x)
    except (TypeError, ValueError):
        return ''


def main():
    wb = openpyxl.load_workbook(FONTE, read_only=True, data_only=True)
    ws = wb['Planilha_Indicadores_municipais']
    linhas = ws.iter_rows(min_row=LINHA_CODIGO, values_only=True)
    codigos = next(linhas)
    descricoes = next(linhas)
    unidades = next(linhas)

    pos = {}
    for i, c in enumerate(codigos):
        if c in INDICADORES:
            pos[INDICADORES[c]] = i
    faltam = set(INDICADORES.values()) - set(pos)
    if faltam:
        print(f'  ERRO: indicadores não encontrados na planilha: {sorted(faltam)}')
        return 1

    i_uf = list(codigos).index('UF')
    i_cod = list(codigos).index('CÓDIGO DO IBGE')
    i_mun = list(codigos).index('MUNICÍPIO')
    i_resp = 0  # RESPONDEU AO MÓDULO DE MANEJO DE RESÍDUOS SÓLIDOS 2024
    i_pop = list(codigos).index('POPULAÇÃO TOTAL')

    registros = []
    for row in linhas:
        if row[i_uf] != 'SP':
            continue
        r = {
            'cod_ibge': row[i_cod],
            'municipio': row[i_mun],
            'respondeu': 'sim' if str(row[i_resp]).strip().lower() == 'sim' else 'nao',
            'populacao': valor(row[i_pop]),
        }
        for nome, i in pos.items():
            r[nome] = valor(row[i])
        registros.append(r)

    print(f'  municípios de SP na planilha: {len(registros)} (esperado {MUNICIPIOS_SP})')
    if len(registros) != MUNICIPIOS_SP:
        print('  ATENÇÃO: contagem diferente do número de municípios do estado.')

    responderam = sum(1 for r in registros if r['respondeu'] == 'sim')
    print(f'  responderam ao módulo:        {responderam} '
          f'({responderam / len(registros):.1%})')

    print('\n  preenchimento por indicador:')
    for nome in INDICADORES.values():
        preenchidos = sum(1 for r in registros if r[nome] != '')
        print(f'    {nome:36s} {preenchidos:4d}  ({preenchidos / len(registros):5.1%})')

    campos = (['cod_ibge', 'municipio', 'respondeu', 'populacao']
              + list(INDICADORES.values()))
    with open(SAIDA, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(sorted(registros, key=lambda r: r['municipio']))

    # dicionário dos indicadores, para quem ler o CSV depois
    with open('sinisa_dicionario.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['campo', 'codigo_sinisa', 'descricao', 'unidade'])
        for cod, nome in INDICADORES.items():
            i = list(codigos).index(cod)
            w.writerow([nome, cod, descricoes[i], unidades[i]])

    print(f'\n  -> {SAIDA} e sinisa_dicionario.csv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
