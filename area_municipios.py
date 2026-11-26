#!/usr/bin/env python3
"""Área de cada município de SP, em km², calculada a partir da malha do IBGE.

Serve à camada de DENSIDADE POPULACIONAL que o item 9 do escopo pede e que até
aqui constava como pendente. Não baixa nada: a malha já está no projeto, e a
área sai da própria geometria.

POR QUE CALCULAR EM VEZ DE BAIXAR
---------------------------------
A tabela de áreas territoriais do IBGE está num agregado que respondeu HTTP 500
nos testes de 21/11/2026. A malha, que já usamos para validar coordenada contra
polígono, carrega a mesma informação — e calcular dela tem a vantagem de a área
ser sempre coerente com o polígono que o mapa desenha.

PRECISÃO
--------
A conta usa projeção cilíndrica de áreas iguais centrada na latitude do próprio
município, o que é exato para áreas pequenas e erra pouco em município grande.
Conferência contra o total oficial do estado (248.219 km²): a soma dos 645 dá
248.852 km², +0,3%. Para densidade populacional — que é lida em ordem de
grandeza, não em casa decimal — isso é folgado. Se algum dia precisar de área
oficial município a município (para publicar o número da área em si, por
exemplo), aí sim vale buscar a tabela do IBGE; para densidade, não precisa.
"""
import csv
import json
import math
import os

from shapely.geometry import shape

MALHA = 'geo_cache/municipios_sp_malha.json'
CONTEXTO = 'contexto_municipios.csv'
SAIDA = 'area_municipios.csv'

RAIO_TERRA_KM = 6371.0
# área oficial do estado, para a conferência de sanidade (IBGE, 2022)
AREA_SP_OFICIAL = 248219.0
TOLERANCIA = 0.02


def area_km2(geometria):
    """Área do polígono em km², por projeção de áreas iguais na latitude dele.

    Um grau de longitude encolhe por cos(latitude); um grau de latitude não.
    Multiplicar a área em graus² pelo fator abaixo converte para km² sem
    depender de pyproj.
    """
    geom = shape(geometria)
    lat0 = math.radians(geom.centroid.y)
    grau_km = (math.pi / 180) * RAIO_TERRA_KM
    return abs(geom.area) * grau_km * grau_km * math.cos(lat0)


def main():
    if not os.path.exists(MALHA):
        raise SystemExit(f'malha não encontrada: {MALHA}')
    malha = json.load(open(MALHA, encoding='utf-8'))

    areas = {}
    for feature in malha['features']:
        cod = str(feature['properties']['codarea'])
        areas[cod] = area_km2(feature['geometry'])

    total = sum(areas.values())
    erro = (total - AREA_SP_OFICIAL) / AREA_SP_OFICIAL
    print(f'{len(areas)} municípios | soma {total:,.0f} km² '
          f'(oficial {AREA_SP_OFICIAL:,.0f}) | erro {100*erro:+.2f}%'
          .replace(',', '.'))
    if abs(erro) > TOLERANCIA:
        raise SystemExit(f'ERRO: desvio de {100*erro:+.2f}% contra o total '
                         f'oficial do estado, acima da tolerância de '
                         f'{100*TOLERANCIA:.0f}%. Não grave este resultado.')

    # junta com a população para já sair a densidade pronta
    ctx = {r['cod_ibge']: r for r in csv.DictReader(open(CONTEXTO, encoding='utf-8'))}
    sem_pop = 0
    with open(SAIDA, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['cod_ibge', 'municipio', 'area_km2', 'populacao', 'densidade_hab_km2'])
        for cod, area in sorted(areas.items()):
            linha = ctx.get(cod, {})
            pop = linha.get('populacao', '')
            dens = f'{float(pop) / area:.2f}' if pop else ''
            if not pop:
                sem_pop += 1
            w.writerow([cod, linha.get('municipio', ''), f'{area:.3f}', pop, dens])

    print(f'-> {SAIDA}' + (f' ({sem_pop} sem população)' if sem_pop else ''))

    # as cinco maiores e as cinco menores densidades, como sanidade visual
    linhas = [r for r in csv.DictReader(open(SAIDA, encoding='utf-8')) if r['densidade_hab_km2']]
    linhas.sort(key=lambda r: float(r['densidade_hab_km2']), reverse=True)
    print('\nmaiores densidades:')
    for r in linhas[:5]:
        print(f"  {r['municipio']:<24}{float(r['densidade_hab_km2']):>10,.0f} hab/km²".replace(',', '.'))
    print('menores densidades:')
    for r in linhas[-5:]:
        print(f"  {r['municipio']:<24}{float(r['densidade_hab_km2']):>10,.1f} hab/km²".replace(',', '.'))


if __name__ == '__main__':
    main()
