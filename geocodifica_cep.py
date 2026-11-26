#!/usr/bin/env python3
"""Segunda passada de geocodificação, por CEP, para os endereços que o Nominatim não achou.

O Nominatim busca o logradouro no OpenStreetMap, que mapeia mal ruas de cidades
pequenas do interior — daí 1.790 endereços (17%) sem coordenada, concentrados
justamente nas regiões que o mapa aponta como vazias.

Mas todos esses registros têm CEP de 8 dígitos, e o CEP tem coordenada em bases
que não dependem do OSM. Duas são usadas aqui, em ordem:

  1. BrasilAPI v2  — em amostra de 60 CEPs: 97% com coordenada, 100% delas dentro
     do município correto, nenhum erro.
  2. AwesomeAPI    — reserva para o que a BrasilAPI não tem. Responde 100%, mas
     8% das coordenadas caem fora do município (acerta o nome da cidade e devolve
     um ponto na Grande SP), então a validação abaixo é obrigatória.

VALIDAÇÃO: toda coordenada é testada contra o polígono do município declarado no
CNPJ. Se cair fora, é descartada. É o que separa as duas APIs — sem isso, a
reserva injetaria erro grosseiro na base.

PRECISÃO — CORREÇÃO DE 26/11/2026. Este texto afirmava que "em CEP de logradouro
cai na rua certa". ESTÁ ERRADO, e a validação original não pegava: ela conferia se
a coordenada caía DENTRO do município, o que o centro da cidade satisfaz sempre.

Medido no cache de 45.264 CEPs: eles resolvem para apenas 880 coordenadas
distintas — 51 CEPs por coordenada. Só em São Paulo, 12.025 CEPs diferentes
devolvem exatamente o mesmo ponto (-23,5475 / -46,63611, a Praça da Sé). Na
prática a BrasilAPI devolve o CENTROIDE DO MUNICÍPIO para quase todo CEP.

Consequência: uma base geocodificada só por CEP não tem distribuição espacial
dentro da cidade — tem uma pilha no centro de cada município. Serve para contagem
por município ou por região, que é de onde vem o `municipio` do CNPJ, e NÃO serve
para desenhar pontos em escala de rua.

A base de resíduos é pouco afetada porque 76% dos seus pontos vieram da 1ª passada,
por endereço (1,2 ponto por coordenada). A base de ampliação é 100% CEP e por isso
tem 68.829 pontos em 850 coordenadas.

O status gravado continua `cep_*` e o popup marca o ponto como aproximado.
"""
import csv
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from shapely.geometry import Point, shape

from enriquece import chave

# O arquivo de entrada pode ser passado por argumento, para a mesma rotina
# servir à base de resíduos e à ampliação (reuso/remanufatura/logística
# reversa), que não compartilham arquivo de propósito — ver monta_ampliacao.py.
# Sem argumento, continua operando a base de resíduos, como sempre operou.
ENTRADA = sys.argv[1] if len(sys.argv) > 1 else 'empresas_sp_circular_geo.csv'
CACHE = 'geo_cache/cep_coordenadas.json'
MALHA = 'geo_cache/municipios_sp_malha_com_ra.json'
UA = {'User-Agent': 'mapa-economia-circular-sp/1.0 (projeto SENAC SP)'}
PAUSA = 0.15
# A latência da API domina o tempo, não a pausa. Em 21/11/2026, com 4 conexões,
# o ritmo medido foi de 102 CEPs/min — 7 h para os 43 mil CEPs da ampliação.
# Subiu para 8 porque a BrasilAPI mostrou folga: nos 14 mil primeiros CEPs houve
# UM único nulo (0,007%), nenhum 429. O que torna a subida segura não é a folga
# medida, e sim a RETENTATIVA abaixo: se a API começar a recusar, o script espera
# e tenta de novo em vez de gravar "sem coordenada" para sempre.
CONCORRENCIA = 8
TENTATIVAS = 3


def _salva_cache(cache):
    """Gravação atômica do cache.

    A versão anterior fazia `json.dump(cache, open(CACHE, 'w'))`, que trunca o
    arquivo ANTES de escrever: um Ctrl-C no meio do dump apagava horas de
    consulta. Agora escreve em .tmp e troca de nome, que é atômico no POSIX.
    """
    tmp = CACHE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cache, f)
    os.replace(tmp, CACHE)


def _pega(url):
    """Devolve o JSON da resposta, ou 'notfound', ou 'erro'.

    Esta distinção é o que impede o cache de ser envenenado. A versão anterior
    tratava QUALQUER exceção como "CEP sem coordenada" e gravava None em
    definitivo — um 429 ou um timeout de rede bastava para o endereço ficar sem
    coordenada para sempre, sem nenhum aviso no relatório final.
    """
    try:
        with urllib.request.urlopen(
                urllib.request.Request(url, headers=UA), timeout=15) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        # 400/404 = a API respondeu que não conhece este CEP. É resposta, não falha.
        return 'notfound' if e.code in (400, 404) else 'erro'
    except Exception:
        return 'erro'


# As duas devolvem uma tupla (lat, lon, fonte) quando acham, 'notfound' quando a
# API respondeu e não tem o CEP, e 'erro' quando a requisição falhou.
def busca_brasilapi(cep):
    d = _pega(f'https://brasilapi.com.br/api/cep/v2/{cep}')
    if not isinstance(d, dict):
        return d
    co = (d.get('location') or {}).get('coordinates') or {}
    if co.get('latitude') and co.get('longitude'):
        return float(co['latitude']), float(co['longitude']), 'cep_brasilapi'
    return 'notfound'


def busca_awesomeapi(cep):
    d = _pega(f'https://cep.awesomeapi.com.br/json/{cep}')
    if not isinstance(d, dict):
        return d
    if d.get('lat') and d.get('lng'):
        return float(d['lat']), float(d['lng']), 'cep_awesomeapi'
    return 'notfound'


def main():
    poligonos = {chave(f['properties']['nome']): shape(f['geometry'])
                 for f in json.load(open(MALHA, encoding='utf-8'))['features']}

    linhas = list(csv.DictReader(open(ENTRADA, encoding='utf-8')))
    campos = list(linhas[0].keys())
    # a ampliação chega sem as colunas de coordenada; a base de resíduos já vem
    # com elas preenchidas pela 1ª passada. Os dois casos passam por aqui.
    for novo in ('latitude', 'longitude', 'geocode_status'):
        if novo not in campos:
            campos.append(novo)
            for r in linhas:
                r[novo] = ''
    pendentes = [r for r in linhas if not r['latitude']]
    ceps = sorted({r['cep'] for r in pendentes if r['cep']})
    print(f'{len(pendentes)} endereços sem coordenada, {len(ceps)} CEPs distintos')

    cache = json.load(open(CACHE, encoding='utf-8')) if os.path.exists(CACHE) else {}
    print(f'{len(cache)} CEPs já em cache')

    faltam = [c for c in ceps if c not in cache]
    print(f'{len(faltam)} CEPs a consultar')
    trava = threading.Lock()
    feitos = [0]
    irresolutos = []

    def consulta(cep):
        """Tenta as duas APIs, com espera crescente entre as tentativas.

        Só grava None quando as DUAS responderam que não têm o CEP. Falha de
        rede que não se resolve em TENTATIVAS vai para `irresolutos` e NÃO entra
        no cache — assim a próxima execução tenta de novo, em vez de herdar um
        "sem coordenada" que nunca foi verdade.
        """
        achado, erro = None, True
        for tentativa in range(TENTATIVAS):
            a = busca_brasilapi(cep)
            if isinstance(a, tuple):
                achado, erro = a, False
                break
            b = busca_awesomeapi(cep)
            if isinstance(b, tuple):
                achado, erro = b, False
                break
            if a == 'notfound' and b == 'notfound':
                achado, erro = None, False
                break
            time.sleep(2 ** tentativa)  # 1s, 2s, 4s

        with trava:
            if erro:
                irresolutos.append(cep)
            else:
                cache[cep] = ({'lat': achado[0], 'lon': achado[1], 'fonte': achado[2]}
                              if achado else None)
            feitos[0] += 1
            if feitos[0] % 100 == 0:
                _salva_cache(cache)
                extra = f' ({len(irresolutos)} erro de rede)' if irresolutos else ''
                print(f'  {feitos[0]}/{len(faltam)} consultados{extra}', flush=True)
        time.sleep(PAUSA)

    if faltam:
        with ThreadPoolExecutor(max_workers=CONCORRENCIA) as pool:
            list(pool.map(consulta, faltam))
    _salva_cache(cache)
    if irresolutos:
        print(f'\nATENÇÃO: {len(irresolutos)} CEPs falharam por rede e ficaram '
              f'FORA do cache de propósito. Rode o script de novo para tentá-los.')

    # aplica, validando cada ponto contra o polígono do município declarado
    aplicados, fora, sem_dado = 0, 0, 0
    por_fonte = {}
    for r in linhas:
        if r['latitude']:
            continue
        c = cache.get(r['cep'])
        if not c:
            sem_dado += 1
            continue
        pol = poligonos.get(chave(r['municipio']))
        if pol and not pol.contains(Point(c['lon'], c['lat'])):
            fora += 1
            continue
        r['latitude'], r['longitude'] = f"{c['lat']:.6f}", f"{c['lon']:.6f}"
        r['geocode_status'] = c['fonte']
        por_fonte[c['fonte']] = por_fonte.get(c['fonte'], 0) + 1
        aplicados += 1

    tmp = ENTRADA + '.tmp'
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)
    os.replace(tmp, ENTRADA)

    total = len(linhas)
    com_coord = sum(1 for r in linhas if r['latitude'])
    print(f'\naplicados: {aplicados} | descartados por cair fora do município: {fora} '
          f'| CEP sem coordenada em nenhuma fonte: {sem_dado}')
    print('por fonte:', por_fonte)
    print(f'cobertura: {com_coord} de {total} ({100 * com_coord / total:.1f}%) '
          f'— era {100 * (com_coord - aplicados) / total:.1f}%')
    print('\nrode agora: enriquece.py -> gerar_app.py')


if __name__ == '__main__':
    sys.exit(main())
