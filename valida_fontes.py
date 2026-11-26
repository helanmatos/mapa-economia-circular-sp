#!/usr/bin/env python3
"""
Validação cruzada entre as fontes novas (CETESB, SINISA, SINIR) e a base de
contexto. Roda ANTES de qualquer número ir para o mapa ou para um documento.

POR QUE ISSO EXISTE
-------------------
Três erros deste projeto passaram porque nenhum número era conferido contra
outra fonte: 105 das 239 usinas de energia ficaram fora do índice por um join
que falhou em silêncio; 1.790 endereços sem coordenada enviesaram o mapa na
direção da conclusão; e três documentos publicados citaram três contagens
diferentes de estabelecimentos. Em todos, o dado "parecia plausível".

As fontes novas medem coisas que se checam entre si:
  - CETESB mede a massa de RSU por município (fiscalização estadual).
  - SINISA traz a massa per capita DECLARADA pelo município.
  - SINIR traz as cooperativas, com capacidade DECLARADA pela cooperativa.
Dado declarado erra; dado cruzado mostra onde.

Saída: validacao_fontes.csv (uma linha por município com os sinais de alerta)
"""
import csv
import sys

import duckdb

from enriquece import chave

# Faixa plausível de geração de RSU por habitante, em kg/hab.dia. A média
# paulista fica em torno de 0,9; abaixo de 0,2 ou acima de 3,0 é erro de
# declaração ou de unidade, não realidade.
PISO_PER_CAPITA, TETO_PER_CAPITA = 0.2, 3.0
# divergência tolerada entre a massa da CETESB e a declarada ao SINISA
TOLERANCIA_MASSA = 2.0   # fator (2x = dobro)


def carrega():
    con = duckdb.connect()
    cetesb = {}
    for r in csv.DictReader(open('cetesb_rsu_iqr.csv', encoding='utf-8')):
        cetesb[r['municipio_norm']] = r
    # O JOIN DO SINISA É POR CÓDIGO IBGE, NÃO POR NOME.
    # O SINISA grafa "Aparecida D Oeste" com espaço onde o IBGE usa apóstrofo
    # (D'Oeste) e escreve Florínia onde o IBGE registra Florínea: oito
    # municípios ficavam de fora casando por nome. O código do IBGE está nas
    # duas bases e não tem variação ortográfica, então o nome serve só para
    # leitura humana. Mesmo motivo pelo qual 105 das 239 usinas de energia
    # ficaram fora do índice quando o join era por nome.
    contexto, cod_para_chave = {}, {}
    for r in csv.DictReader(open('contexto_municipios.csv', encoding='utf-8')):
        k = chave(r['municipio'])
        contexto[k] = r
        cod_para_chave[r['cod_ibge']] = k
    sinisa, sem_codigo = {}, []
    for r in csv.DictReader(open('sinisa_residuos.csv', encoding='utf-8')):
        k = cod_para_chave.get(str(r['cod_ibge']))
        if k is None:
            sem_codigo.append(r['municipio'])
            continue
        sinisa[k] = r
    if sem_codigo:
        print(f'  AVISO: {len(sem_codigo)} municípios do SINISA sem código '
              f'correspondente: {sem_codigo[:6]}')
    coops = {}
    for r in csv.DictReader(open('catadores_sp.csv', encoding='utf-8')):
        k = cod_para_chave.get(str(r['cod_ibge']), chave(r['municipio']))
        coops.setdefault(k, []).append(r)
    return con, cetesb, sinisa, contexto, coops


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main():
    _con, cetesb, sinisa, contexto, coops = carrega()
    print(f'  CETESB:   {len(cetesb)} municípios')
    print(f'  SINISA:   {len(sinisa)} municípios')
    print(f'  contexto: {len(contexto)} municípios')
    print(f'  SINIR:    {sum(len(v) for v in coops.values())} organizações '
          f'em {len(coops)} municípios')

    # o casamento tem de ser total: os três conjuntos são o mesmo estado
    só_cetesb = set(cetesb) - set(sinisa)
    só_sinisa = set(sinisa) - set(cetesb)
    if só_cetesb or só_sinisa:
        print(f'\n  ERRO DE JOIN: {len(só_cetesb)} só na CETESB, '
              f'{len(só_sinisa)} só no SINISA')
        print(f'    CETESB: {sorted(só_cetesb)[:8]}')
        print(f'    SINISA: {sorted(só_sinisa)[:8]}')
        return 1
    print('\n  join CETESB x SINISA: 645/645, sem sobra de nenhum lado')

    sem_coop = set(cetesb) - set(coops)
    print(f'  municípios sem cooperativa no SINIR: {len(sem_coop)} '
          f'({len(sem_coop) / len(cetesb):.1%})')

    linhas, alertas = [], {'per_capita': [], 'massa': [], 'iqr_x_inadequada': [],
                           'coop_sem_seletiva': []}
    for k, c in cetesb.items():
        s = sinisa[k]
        ctx = contexto.get(k, {})
        pop = num(s['populacao']) or num(ctx.get('populacao'))
        rsu = num(c['rsu_t_dia'])
        iqr = num(c['iqr_2025'])
        inad = num(s['disposicao_inadequada_pct'])
        decl = num(s['massa_per_capita_kg_hab_dia'])
        seletiva = num(s['cobertura_coleta_seletiva_pct'])
        n_coop = len(coops.get(k, []))

        # 1. geração por habitante medida pela CETESB
        per_capita = (rsu * 1000 / pop) if (rsu and pop) else None
        if per_capita is not None and not (PISO_PER_CAPITA <= per_capita <= TETO_PER_CAPITA):
            alertas['per_capita'].append((k, round(per_capita, 2), int(pop)))

        # 2. massa declarada ao SINISA contra a medida pela CETESB
        razao = None
        if per_capita and decl:
            razao = decl / per_capita
            if razao > TOLERANCIA_MASSA or razao < 1 / TOLERANCIA_MASSA:
                alertas['massa'].append((k, round(decl, 2), round(per_capita, 2),
                                         round(razao, 1)))

        # 3. aterro bem avaliado pela CETESB e disposição "inadequada" no SINISA
        if iqr is not None and inad is not None and iqr >= 8.0 and inad >= 50:
            alertas['iqr_x_inadequada'].append((k, iqr, inad))

        # 4. cooperativa cadastrada e nenhuma cobertura de coleta seletiva
        if n_coop > 0 and seletiva == 0:
            alertas['coop_sem_seletiva'].append((k, n_coop))

        linhas.append({
            'municipio': c['municipio'], 'municipio_norm': k,
            'regiao_administrativa': c['regiao_administrativa'],
            'populacao': int(pop) if pop else '',
            'rsu_t_dia_cetesb': c['rsu_t_dia'],
            'per_capita_cetesb_kg_hab_dia': round(per_capita, 3) if per_capita else '',
            'per_capita_declarado_sinisa': s['massa_per_capita_kg_hab_dia'],
            'razao_declarado_medido': round(razao, 2) if razao else '',
            'iqr_2025_cetesb': c['iqr_2025'],
            'disposicao_inadequada_pct_sinisa': s['disposicao_inadequada_pct'],
            'cobertura_seletiva_pct_sinisa': s['cobertura_coleta_seletiva_pct'],
            'recuperacao_total_pct_sinisa': s['recuperacao_total_pct'],
            'cooperativas_sinir': n_coop,
            'respondeu_sinisa': s['respondeu'],
        })

    print('\n  --- ALERTAS ---')
    a = alertas['per_capita']
    print(f'\n  1. geração por habitante fora da faixa '
          f'{PISO_PER_CAPITA}-{TETO_PER_CAPITA} kg/hab.dia (CETESB): {len(a)}')
    for k, v, pop in sorted(a, key=lambda x: -x[1])[:8]:
        print(f'       {k:32s} {v:7.2f} kg/hab.dia  (pop {pop:,})')

    a = alertas['massa']
    print(f'\n  2. massa declarada ao SINISA divergindo mais de {TOLERANCIA_MASSA:.0f}x '
          f'da medida pela CETESB: {len(a)}')
    for k, d, m, r in sorted(a, key=lambda x: -x[3])[:8]:
        print(f'       {k:32s} declarado {d:6.2f} x medido {m:5.2f}  = {r:5.1f}x')

    a = alertas['iqr_x_inadequada']
    print(f'\n  3. aterro com IQR >= 8,0 na CETESB mas disposição inadequada '
          f'>= 50% no SINISA: {len(a)}')
    for k, i, n in sorted(a, key=lambda x: -x[2])[:8]:
        print(f'       {k:32s} IQR {i:4.1f}  inadequada {n:5.1f}%')

    a = alertas['coop_sem_seletiva']
    print(f'\n  4. município com cooperativa no SINIR e cobertura de coleta '
          f'seletiva zero no SINISA: {len(a)}')
    for k, n in sorted(a, key=lambda x: -x[1])[:8]:
        print(f'       {k:32s} {n} cooperativa(s)')

    with open('validacao_fontes.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(sorted(linhas, key=lambda r: r['municipio']))
    print('\n  -> validacao_fontes.csv')

    total = sum(len(v) for v in alertas.values())
    print(f'\n  total de municípios com ao menos um alerta: {total} ocorrências')
    return 0


if __name__ == '__main__':
    sys.exit(main())
