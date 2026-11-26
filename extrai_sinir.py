#!/usr/bin/env python3
"""
Extrai do SINIR (Sistema Nacional de Informações sobre a Gestão dos Resíduos
Sólidos, MMA) o cadastro de organizações de catadoras e catadores em São Paulo.

Fonte: dados_fontes/catadores.csv  (registros de 16 a 19/11/2026)
Saída: catadores_sp.csv

DUAS ARMADILHAS DO FORMATO
--------------------------
1. UMA ORGANIZAÇÃO OCUPA VÁRIAS LINHAS. O CSV é a exportação achatada de um
   formulário: a primeira linha traz os campos simples e as seguintes, com o
   nome em branco, continuam APENAS os campos de lista (materiais, veículos,
   municípios atendidos). São 15.658 linhas para 1.323 organizações no país.
   Ler linha a linha dá 15.658 "organizações" e perde todos os valores de lista
   fora do primeiro. Por isso agrupamos em blocos: linha com nome abre um bloco,
   linhas sem nome pertencem ao bloco aberto.

2. DUAS COLUNAS ESTÃO COM OS RÓTULOS TROCADOS. O cabeçalho diz que a coluna 118
   é "Materiais vendidos" e a 119 é "dificuldade de venda", mas o conteúdo é o
   contrário: a 118 responde sim/não e a 119 traz o material (papel-papelão em
   203 registros, PET em 199, vidro em 190). As duas andam pareadas, uma dupla
   por material. Confiar no rótulo faz a lista de materiais virar "sim/não".
   Por isso o acesso aqui é POR POSIÇÃO, com os nomes corrigidos.
"""
import csv
import json
import sys
from collections import Counter

csv.field_size_limit(10 ** 7)

FONTE = 'dados_fontes/catadores.csv'
SAIDA = 'catadores_sp.csv'
MALHA = 'geo_cache/municipios_sp_malha_com_ra.json'
UF_SP = '35'
# teto de plausibilidade da capacidade declarada, em t/mês por associado. Uma
# triagem manual rende ordem de 5 a 15 t/mês por pessoa; 50 é folgado de
# propósito, para marcar só o que é claramente erro de unidade.
TETO_TON_POR_ASSOCIADO = 50

# Acesso por POSIÇÃO: ver armadilha 2 no docstring.
COL = {
    'envio': 0, 'nome': 1, 'email': 2, 'telefone': 3,
    'cep': 4, 'logradouro': 5, 'bairro': 6, 'numero': 7,
    'municipio': 8, 'cod_ibge': 9, 'uf_nome': 10, 'uf': 11,
    'loc_precisa': 12, 'lat': 13, 'lon': 14,
    'associados': 27, 'associados_mulheres': 28,
    'ano_criacao': 35, 'cnpj_situacao': 37, 'cnpj': 38,
    'forma_juridica': 25,
    'renda_media': 46,
    'parceria_municipal': 47, 'apoio_municipal': 49,
    'servico_coleta': 62, 'quais_coleta': 63,
    'beneficiamento': 64, 'origem_residuos': 66,
    'coleta_outros_mun': 68, 'mun_atendido': 69, 'mun_atendido_cod': 70,
    'apoio_log_reversa': 73, 'credito_log_reversa': 75,
    'recebe_ton_mes': 108, 'tipo_triagem': 109,
    'dificuldade_venda': 118,   # rótulo do arquivo diz "Materiais vendidos"
    'material_vendido': 119,    # rótulo do arquivo diz "dificuldade venda"
    'comprador': 120, 'armazenamento': 122,
    'capacidade_ton_mes': 124, 'rejeito_ton_mes': 126,
    'destinacao_final': 127,
    'habilitado': 138,
}

# campos que são lista: o valor pode continuar nas linhas seguintes do bloco
LISTAS = ['material_vendido', 'comprador', 'beneficiamento', 'quais_coleta',
          'origem_residuos', 'mun_atendido', 'mun_atendido_cod', 'armazenamento',
          'apoio_municipal']


def blocos(linhas):
    """Agrupa as linhas por organização (ver armadilha 1 no docstring)."""
    saida, atual = [], None
    for r in linhas:
        if r[COL['nome']].strip():
            atual = {'cabeca': r, 'cont': []}
            saida.append(atual)
        elif atual is not None:
            atual['cont'].append(r)
    return saida


def celula(linha, campo):
    """Duas linhas do arquivo vêm com 138 colunas em vez de 139."""
    i = COL[campo]
    return linha[i].strip() if i < len(linha) else ''


def simples(bloco, campo):
    return celula(bloco['cabeca'], campo)


def lista(bloco, campo):
    i = COL[campo]
    vistos, saida = set(), []
    for r in [bloco['cabeca']] + bloco['cont']:
        v = r[i].strip() if i < len(r) else ''
        if v and v not in vistos:
            vistos.add(v)
            saida.append(v)
    return saida


def pares_material(bloco):
    """Devolve [(material, tem_dificuldade)] lendo as duas colunas pareadas."""
    saida = []
    for r in [bloco['cabeca']] + bloco['cont']:
        mat = celula(r, 'material_vendido')
        dif = celula(r, 'dificuldade_venda')
        if mat and mat not in ('sim', 'nao'):
            saida.append((mat, dif == 'sim'))
    return saida


def numero(x):
    try:
        return float(str(x).replace(',', '.'))
    except (TypeError, ValueError):
        return ''


def carrega_malha():
    """Polígonos dos municípios, para validar se a coordenada cai no estado."""
    try:
        from shapely.geometry import shape
        from shapely.ops import unary_union
    except ImportError:
        print('  AVISO: shapely ausente, coordenadas não serão validadas.')
        return None, {}
    gj = json.load(open(MALHA, encoding='utf-8'))
    por_codigo = {}
    for f in gj['features']:
        p = f['properties']
        # a malha do IBGE nomeia o código do município de 'codarea'
        cod = str(p.get('codarea') or '')
        if cod:
            por_codigo[cod] = shape(f['geometry'])
    return unary_union(list(por_codigo.values())), por_codigo


def main():
    with open(FONTE, encoding='utf-8') as f:
        linhas = list(csv.reader(f, delimiter=';'))
    cabecalho, dados = linhas[0], linhas[1:]
    if len(cabecalho) != 139:
        print(f'  ERRO: cabeçalho com {len(cabecalho)} colunas, esperado 139.')
        print('  O layout do SINIR mudou: as posições em COL precisam ser refeitas.')
        return 1

    todos = blocos(dados)
    sp = [b for b in todos if simples(b, 'uf') == UF_SP]
    print(f'  organizações no país: {len(todos)}')
    print(f'  organizações em SP:   {len(sp)}')
    print(f'  municípios distintos: {len({simples(b, "cod_ibge") for b in sp})}')

    estado, por_codigo = carrega_malha()
    registros, fora, sem_coord = [], 0, 0
    for b in sp:
        lat, lon = numero(simples(b, 'lat')), numero(simples(b, 'lon'))
        valida = ''
        if lat == '' or lon == '':
            sem_coord += 1
        elif estado is not None:
            from shapely.geometry import Point
            pt = Point(lon, lat)
            poly = por_codigo.get(simples(b, 'cod_ibge'))
            if poly is not None and poly.contains(pt):
                valida = 'municipio'
            elif estado.contains(pt):
                valida = 'estado'
            else:
                valida = 'fora'
                fora += 1

        materiais = pares_material(b)
        registros.append({
            'nome': simples(b, 'nome'),
            'cnpj': simples(b, 'cnpj'),
            'cnpj_situacao': simples(b, 'cnpj_situacao'),
            'municipio': simples(b, 'municipio'),
            'cod_ibge': simples(b, 'cod_ibge'),
            'bairro': simples(b, 'bairro'),
            'cep': simples(b, 'cep'),
            'latitude': lat, 'longitude': lon, 'coordenada': valida,
            'forma_juridica': simples(b, 'forma_juridica'),
            'ano_criacao': simples(b, 'ano_criacao'),
            'associados': numero(simples(b, 'associados')),
            'associados_mulheres': numero(simples(b, 'associados_mulheres')),
            'renda_media': simples(b, 'renda_media'),
            'recebe_ton_mes': numero(simples(b, 'recebe_ton_mes')),
            'capacidade_ton_mes': numero(simples(b, 'capacidade_ton_mes')),
            'rejeito_ton_mes': numero(simples(b, 'rejeito_ton_mes')),
            'materiais': '|'.join(m for m, _ in materiais),
            'materiais_com_dificuldade': '|'.join(m for m, d in materiais if d),
            'beneficiamento': '|'.join(lista(b, 'beneficiamento')),
            'quais_coleta': '|'.join(lista(b, 'quais_coleta')),
            'origem_residuos': '|'.join(lista(b, 'origem_residuos')),
            'compradores': '|'.join(lista(b, 'comprador')),
            'destinacao_final': simples(b, 'destinacao_final'),
            'municipios_atendidos': '|'.join(lista(b, 'mun_atendido')),
            'parceria_municipal': simples(b, 'parceria_municipal'),
            'apoio_log_reversa': simples(b, 'apoio_log_reversa'),
            'credito_log_reversa': simples(b, 'credito_log_reversa'),
            'habilitado_programa': simples(b, 'habilitado'),
        })

    print(f'\n  coordenada dentro do município declarado: '
          f'{sum(1 for r in registros if r["coordenada"] == "municipio")}')
    print(f'  dentro do estado, fora do município:      '
          f'{sum(1 for r in registros if r["coordenada"] == "estado")}')
    print(f'  fora do estado (descartar no mapa):       {fora}')
    print(f'  sem coordenada:                           {sem_coord}')

    assoc = sum(r['associados'] for r in registros if r['associados'] != '')
    print(f'\n  associados somados:        {assoc:,.0f}')

    # CAPACIDADE DECLARADA TEM OUTLIER GROSSEIRO E NÃO PODE SER SOMADA CRUA.
    # O formulário pede toneladas/mês, mas parte das organizações respondeu em
    # quilos: uma cooperativa de 23 associados declara 80.000 t/mês, outra de 10
    # associados declara 60.000. Somando tudo dá 380 mil t/mês — 31% de TODO o
    # RSU do estado (1,23 milhão t/mês pela CETESB), contra uma recuperação
    # média de 2,8% medida pelo SINISA. A mediana é 100 t/mês.
    # Marcamos o registro como suspeito e somamos só os plausíveis, para que
    # ninguém publique o total cru por engano.
    for r in registros:
        a = r['associados']
        # o teto vale para os DOIS campos de massa: há organização cujo
        # recebimento declarado supera a própria capacidade declarada
        pico = max((v for v in (r['capacidade_ton_mes'], r['recebe_ton_mes'])
                    if v != ''), default='')
        r['massa_suspeita'] = ('sim' if pico != '' and a not in ('', 0)
                               and pico / a > TETO_TON_POR_ASSOCIADO else 'nao')
    plaus = [r for r in registros if r['massa_suspeita'] == 'nao']
    cap = sum(r['capacidade_ton_mes'] for r in plaus if r['capacidade_ton_mes'] != '')
    rec = sum(r['recebe_ton_mes'] for r in plaus if r['recebe_ton_mes'] != '')
    print(f'  capacidade (só plausíveis): {cap:,.0f} t/mês em {len(plaus)} organizações')
    print(f'  recebimento (só plausíveis):{rec:,.0f} t/mês')
    print(f'  declarações descartadas:    {len(registros) - len(plaus)} '
          f'(acima de {TETO_TON_POR_ASSOCIADO} t/mês por associado)')
    lr = sum(1 for r in registros if r['apoio_log_reversa'] == 'sim')
    cred = sum(1 for r in registros if r['credito_log_reversa'] == 'sim')
    print(f'  apoiam logística reversa:  {lr}')
    print(f'  comercializam crédito LR:  {cred}')

    mats = Counter()
    for r in registros:
        for m in r['materiais'].split('|'):
            if m:
                mats[m] += 1
    print(f'\n  materiais mais citados: {mats.most_common(6)}')

    with open(SAIDA, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(registros[0]))
        w.writeheader()
        w.writerows(sorted(registros, key=lambda r: (r['municipio'], r['nome'])))
    print(f'\n  -> {SAIDA}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
