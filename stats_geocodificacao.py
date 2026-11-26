#!/usr/bin/env python3
"""Apura os números da geocodificação a partir do resultado, não de valores fixos.

Existe porque a prosa do documento e do README trazia os números das duas passadas
escritos à mão (8.719, 1.790, 1.785...). Quando a base do CNPJ foi atualizada de
junho para setembro de 2026 esses números mudaram todos, e texto fixo mente em
silêncio — exatamente o modo de falha que esta entrega já tinha pagado caro.

Fonte da verdade: a coluna geocode_status de empresas_sp_circular_enriquecido.csv.
  1ª passada (Nominatim/OSM): endereco_estruturado, endereco_livre, cep_aproximado
  2ª passada (coordenada do CEP): cep_brasilapi, cep_awesomeapi
  sem coordenada: falhou, fora_dos_limites_sp, nao_processado, vazio

A 1ª passada inclui cep_aproximado porque é o 3º fallback DELA (consulta ao
Nominatim só com o CEP), não a segunda passada.
"""
import csv
import collections

ARQUIVO = 'empresas_sp_circular_enriquecido.csv'

PRIMEIRA = {'endereco_estruturado', 'endereco_livre', 'cep_aproximado'}
SEGUNDA = {'cep_brasilapi', 'cep_awesomeapi'}


def apura(arquivo=ARQUIVO):
    linhas = list(csv.DictReader(open(arquivo, encoding='utf-8')))
    st = collections.Counter(r['geocode_status'] for r in linhas)

    total = len(linhas)
    p1 = sum(v for k, v in st.items() if k in PRIMEIRA)
    p2 = sum(v for k, v in st.items() if k in SEGUNDA)
    com_coord = sum(1 for r in linhas if r['latitude'])
    sem_coord = total - com_coord

    # falha da 1ª passada por RA: o que ela NÃO achou (e a 2ª teve de recuperar).
    # Mede o viés regional que a 1ª passada introduzia no mapa.
    por_ra = collections.defaultdict(lambda: {'total': 0, 'sem_coord': 0})
    for r in linhas:
        ra = r.get('regiao_administrativa') or '(sem RA)'
        por_ra[ra]['total'] += 1
        if r['geocode_status'] not in PRIMEIRA:
            por_ra[ra]['sem_coord'] += 1
    falha_ra = sorted(
        ((ra, dict(d, pct=100 * d['sem_coord'] / d['total'] if d['total'] else 0))
         for ra, d in por_ra.items()),
        key=lambda x: -x[1]['pct'])

    # CEPs distintos entre os que a 1ª passada não achou
    ceps = {r['cep'] for r in linhas
            if r['geocode_status'] not in PRIMEIRA and r['cep']}

    return {
        'total': total,
        'primeira_passada': p1,
        'pct_primeira': 100 * p1 / total if total else 0,
        'faltou_apos_primeira': total - p1,
        'ceps_distintos': len(ceps),
        'segunda_passada': p2,
        'com_coord': com_coord,
        'sem_coord': sem_coord,
        'pct_com_coord': 100 * com_coord / total if total else 0,
        'pontos_por_cep': sum(v for k, v in st.items()
                              if k in SEGUNDA or k == 'cep_aproximado'),
        'status': dict(st),
        'falha_ra_primeira': falha_ra,
        'pior_falha_ra': falha_ra[0] if falha_ra else None,
    }


if __name__ == '__main__':
    d = apura()
    print(f"total de estabelecimentos ....... {d['total']:,}".replace(',', '.'))
    print(f"1a passada (Nominatim/OSM) ...... {d['primeira_passada']:,} "
          f"({d['pct_primeira']:.1f}%)".replace(',', '.'))
    print(f"faltou apos a 1a passada ........ {d['faltou_apos_primeira']:,} "
          f"em {d['ceps_distintos']:,} CEPs distintos".replace(',', '.'))
    print(f"2a passada (coordenada do CEP) .. {d['segunda_passada']:,}".replace(',', '.'))
    print(f"no mapa ......................... {d['com_coord']:,} "
          f"({d['pct_com_coord']:.1f}%)".replace(',', '.'))
    print(f"sem coordenada .................. {d['sem_coord']:,}".replace(',', '.'))
    print(f"pontos com precisao de CEP ...... {d['pontos_por_cep']:,}".replace(',', '.'))
    print('\nstatus:')
    for k, v in sorted(d['status'].items(), key=lambda x: -x[1]):
        print(f"  {k:<24}{v:,}".replace(',', '.'))
    print('\nfalha da 1a passada por RA (as 6 piores):')
    for ra, x in d['falha_ra_primeira'][:6]:
        print(f"  {ra:<32}{x['sem_coord']:>6}/{x['total']:<6} {x['pct']:5.1f}%")
