#!/usr/bin/env python3
"""Geocodificação POR ENDEREÇO das camadas da ampliação que vão ao mapa principal.

    python geocodifica_ampliacao.py coletar [principal|reuso]
    python geocodifica_ampliacao.py juntar   [principal|reuso]

Sem escopo, opera 'principal' (logística reversa + remanufatura).

POR QUE ESTE SCRIPT EXISTE
--------------------------
A ampliação de 21/11/2026 foi localizada só por CEP, e em 26/11 mediu-se o efeito
disso: a BrasilAPI devolve o CENTRO DO MUNICÍPIO para quase todo CEP, e os 68.829
pontos caem em 850 coordenadas. Em São Paulo, 12.025 CEPs diferentes devolvem o
mesmo ponto. Isso não afeta contagem por município ou região — o município vem do
CNPJ —, mas torna falso o desenho dos pontos em escala de rua.

Logística reversa e remanufatura dividem o mapa principal com a base de resíduos,
que é 76% geocodificada por endereço. Precisam da mesma precisão, e são cerca de 8,2 mil
endereços distintos.

O reuso roda em NÍVEL DE LOGRADOURO (escopo 'reuso'), por volume: são 55.884
endereços completos contra 39.773 logradouros, cerca de dez horas a menos. O ganho
que importa está nos dois casos — sair do centro do município para a rua certa.
(As duas contagens saem da chave de hoje, já com endereco_limpo aplicado.)

DUAS DIFERENÇAS EM RELAÇÃO AO geocodifica.py
--------------------------------------------
1. NÃO HÁ QUEDA PARA CEP. O geocodifica.py, quando não acha o endereço, consulta o
   CEP e grava `cep_aproximado`. Aqui isso seria inútil e enganoso: a coordenada de
   CEP já está na base, e é exatamente dela que estamos tentando sair. Endereço que
   o Nominatim não acha simplesmente mantém o que já tinha.

2. VALIDAÇÃO PELO POLÍGONO DO MUNICÍPIO, não por caixa envolvente do estado. O
   geocodifica.py aceita qualquer ponto dentro de um retângulo que cobre SP
   inteiro, o que deixa passar erro grosseiro — um endereço de Santos casado com
   uma rua homônima em Ribeirão Preto fica dentro do retângulo. Aqui o ponto tem
   de cair dentro do município declarado no CNPJ, como já faz o geocodifica_cep.py.
"""
import csv
import json
import os
import sys
import time

from shapely.geometry import Point, shape

import endereco_limpo
from enriquece import chave as chave_municipio
from geocodifica import HEADERS, NOMINATIM, RATE_SLEEP  # mesma política de uso
import requests

ENTRADA = 'empresas_sp_ampliacao_enriquecido.csv'
MALHA = 'geo_cache/municipios_sp_malha_com_ra.json'

# Dois escopos, com caches separados. "principal" são as camadas que dividem o
# mapa com a base de resíduos e precisam da mesma precisão; "reuso" é o tema
# próprio, muito maior, e por isso roda depois — NUNCA ao mesmo tempo, porque
# dois processos dobrariam a taxa de requisição contra um serviço público.
#
# NÍVEL: 'numero' consulta o endereço completo; 'logradouro' consulta só a rua.
# O reuso usa logradouro porque o volume não cabe de outro jeito: 55.884 endereços
# completos contra 39.773 logradouros, e o ganho que importa está
# nos dois casos — sair do CENTRO DO MUNICÍPIO, onde o CEP põe tudo, para a rua
# certa. O que se perde é o número na quadra, que o popup já declarava como
# aproximado de qualquer forma.
ESCOPOS = {
    'principal': {'cats': ('Logística reversa', 'Remanufatura'),
                  'cache': 'geo_cache/ampliacao_enderecos.jsonl',
                  'nivel': 'numero'},
    'reuso': {'cats': ('Reuso',),
              'cache': 'geo_cache/ampliacao_reuso_logradouros.jsonl',
              'nivel': 'logradouro'},
}
CATEGORIAS = ESCOPOS['principal']['cats']
CACHE = ESCOPOS['principal']['cache']
NIVEL = ESCOPOS['principal']['nivel']


def define_escopo(nome):
    global CATEGORIAS, CACHE, NIVEL
    if nome not in ESCOPOS:
        sys.exit(f'escopo inválido: {nome!r}. Use: {", ".join(ESCOPOS)}')
    e = ESCOPOS[nome]
    CATEGORIAS, CACHE, NIVEL = e['cats'], e['cache'], e['nivel']


def chave(r):
    """Identidade do que vai ser consultado, conforme o nível do escopo.

    No nível 'logradouro' o CEP sai da chave de propósito: uma rua longa tem vários
    CEPs e, mantido na chave, cada trecho viraria uma consulta repetida do MESMO
    logradouro — que é justamente o custo que este nível existe para evitar.

    O nome vai LIMPO do qualificador de faixa da Receita (ver endereco_limpo.py).
    Isso também junta na mesma chave os trechos de uma rua que só diferem pelo
    qualificador — que é o comportamento certo: é a mesma rua.
    """
    rua = endereco_limpo.logradouro(r['logradouro'])
    if NIVEL == 'logradouro':
        return '|'.join([r['tipo_logradouro'], rua, r['municipio']])
    return '|'.join([r['cep'], rua, r['numero'], r['bairro'], r['municipio']])


def consulta(params):
    try:
        r = requests.get(NOMINATIM, params=params, headers=HEADERS, timeout=20)
        time.sleep(RATE_SLEEP)
        if r.status_code != 200:
            return None
        d = r.json()
        if d:
            return float(d[0]['lat']), float(d[0]['lon'])
    except Exception:
        time.sleep(RATE_SLEEP)
    return None


def geocodifica(r):
    """Só endereço, nunca CEP. Ver a nota 1 no cabeçalho."""
    limpo = endereco_limpo.logradouro(r['logradouro'])
    if NIVEL == 'logradouro':
        rua = f"{r['tipo_logradouro']} {limpo}".strip()
        # sem postalcode: no nível de rua ele sobre-restringe e faz o Nominatim
        # devolver nada para logradouro que atravessa vários CEPs
        achado = consulta({'format': 'jsonv2', 'limit': 1, 'country': 'Brazil',
                           'city': r['municipio'], 'street': rua})
        if achado:
            return achado[0], achado[1], 'logradouro_estruturado'
        achado = consulta({'format': 'jsonv2', 'limit': 1,
                           'q': f'{rua}, {r["municipio"]}, SP, Brasil'})
        if achado:
            return achado[0], achado[1], 'logradouro_livre'
        return None, None, 'falhou'

    rua = f"{r['tipo_logradouro']} {limpo} {r['numero']}".strip()
    achado = consulta({'format': 'jsonv2', 'limit': 1, 'country': 'Brazil',
                       'city': r['municipio'], 'street': rua, 'postalcode': r['cep']})
    if achado:
        return achado[0], achado[1], 'endereco_estruturado'
    texto = f"{rua}, {r['bairro']}, {r['municipio']}, SP, Brasil"
    achado = consulta({'format': 'jsonv2', 'limit': 1, 'q': texto})
    if achado:
        return achado[0], achado[1], 'endereco_livre'
    return None, None, 'falhou'


def alvos():
    vistos = {}
    for r in csv.DictReader(open(ENTRADA, encoding='utf-8')):
        if r['categoria_iso'] not in CATEGORIAS:
            continue
        vistos.setdefault(chave(r), r)
    return vistos


def carrega_cache():
    if not os.path.exists(CACHE):
        return {}
    out = {}
    with open(CACHE, encoding='utf-8') as f:
        for linha in f:
            linha = linha.strip()
            if not linha:
                continue
            try:
                d = json.loads(linha)
            except json.JSONDecodeError:
                continue          # linha truncada por interrupção: refaz
            out[d['key']] = d
    return out


def coletar():
    ends = alvos()
    feitos = carrega_cache()
    pend = [k for k in ends if k not in feitos]
    rot = 'logradouros' if NIVEL == 'logradouro' else 'endereços'
    print(f'{len(ends)} {rot} distintos | {len(feitos)} em cache | {len(pend)} a consultar')
    print(f'estimativa: {len(pend) * RATE_SLEEP / 3600:.1f} h')
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, 'a', encoding='utf-8') as f:
        for i, k in enumerate(pend, 1):
            lat, lon, status = geocodifica(ends[k])
            f.write(json.dumps({'key': k, 'lat': lat, 'lon': lon, 'status': status},
                               ensure_ascii=False) + '\n')
            f.flush()
            if i % 100 == 0 or i == len(pend):
                print(f'  {i}/{len(pend)} consultados', flush=True)
    print('COLETA CONCLUÍDA')


def juntar():
    cache = carrega_cache()
    poligonos = {chave_municipio(f['properties']['nome']): shape(f['geometry'])
                 for f in json.load(open(MALHA, encoding='utf-8'))['features']}
    linhas = list(csv.DictReader(open(ENTRADA, encoding='utf-8')))
    campos = list(linhas[0].keys())

    trocados = fora = sem_achar = 0
    por_status = {}
    for r in linhas:
        if r['categoria_iso'] not in CATEGORIAS:
            continue
        d = cache.get(chave(r))
        if not d or d['lat'] is None:
            sem_achar += 1
            continue
        pol = poligonos.get(chave_municipio(r['municipio']))
        if pol and not pol.contains(Point(d['lon'], d['lat'])):
            fora += 1
            continue
        r['latitude'] = f"{d['lat']:.6f}"
        r['longitude'] = f"{d['lon']:.6f}"
        r['geocode_status'] = d['status']
        por_status[d['status']] = por_status.get(d['status'], 0) + 1
        trocados += 1

    tmp = ENTRADA + '.tmp'
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)
    os.replace(tmp, ENTRADA)

    alvo = [r for r in linhas if r['categoria_iso'] in CATEGORIAS]
    coords = len({(r['latitude'], r['longitude']) for r in alvo if r['latitude']})
    print(f'{len(alvo)} estabelecimentos nas camadas do mapa principal')
    print(f'  coordenada trocada por endereço: {trocados} ({100*trocados/len(alvo):.1f}%)')
    print(f'  por status: {por_status}')
    print(f'  descartados por cair fora do município: {fora}')
    print(f'  não encontrado (mantiveram a coordenada do CEP): {sem_achar}')
    print(f'  coordenadas distintas agora: {coords}')
    print('\nrode agora: gerar_app.py')


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in ('coletar', 'juntar'):
        sys.exit(__doc__)
    define_escopo(sys.argv[2] if len(sys.argv) > 2 else 'principal')
    (coletar if sys.argv[1] == 'coletar' else juntar)()
