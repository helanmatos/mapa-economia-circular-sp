#!/usr/bin/env python3
"""Guarda a coleção de pontos em colunas, em vez de um objeto por ponto.

O PROBLEMA
----------
GeoJSON repete o NOME de cada campo em cada feature. Com 24 mil pontos no
`index.html` e 17 campos por ponto, são cerca de 4 MB só de nomes de campo. Pior:
valores como "Privada" (99,5% dos pontos), "Microempresa" (86%) ou
"10ª Presidente Prudente" se repetem dezenas de milhares de vezes por extenso.

Medido em 21/11/2026: a coleção inline ocupava 13,93 MB e o arquivo de reuso
22,0 MB — os dois acima do que o ambiente de publicação aceita, e lentos de
baixar mesmo onde cabem.

O FORMATO
---------
Cada campo vira uma COLUNA. A coluna cujos valores se repetem muito vira um
dicionário de valores distintos mais um vetor de índices; a que é quase toda
distinta (nome, razão social, endereço) fica como está, porque dicionário ali só
acrescentaria indireção.

A decisão é automática, por cardinalidade — não há lista de campos escrita à mão
que possa ficar desatualizada quando um campo novo entrar.

    {"n": 24162,
     "lon": [...], "lat": [...],
     "col": {"tipo":   {"dic": ["Privada","Cooperativa",...], "i": [0,0,1,...]},
             "nome":   {"v": ["COOPERADAM", ...]}}}

O NAVEGADOR RECONSTRÓI A COLEÇÃO IDÊNTICA (ver expandePontos no gerar_app.py),
então nenhuma outra parte do app sabe que este formato existe: quem lê
`geojsonPontos.features[i].properties.x` continua lendo a mesma coisa.
"""

# Acima desta fração de valores distintos, dicionário deixa de compensar: o vetor
# de índices passa a custar quase o mesmo que os valores, e sobra a indireção.
LIMITE_DICIONARIO = 0.4


def compacta(colecao):
    """FeatureCollection de pontos -> estrutura colunar."""
    feats = colecao['features']
    n = len(feats)
    if not n:
        return {'n': 0, 'lon': [], 'lat': [], 'col': {}}

    lon = [f['geometry']['coordinates'][0] for f in feats]
    lat = [f['geometry']['coordinates'][1] for f in feats]

    # união de todas as chaves: os pontos não têm todos o mesmo conjunto (os de
    # reuso vêm enxutos, os de energia têm 'proprietario')
    chaves = []
    vistas = set()
    for f in feats:
        for k in f['properties']:
            if k not in vistas:
                vistas.add(k)
                chaves.append(k)

    # AUSÊNCIA É DIFERENTE DE VAZIO. Os pontos não têm todos o mesmo conjunto de
    # campos — os de reuso vêm enxutos de propósito —, e preencher o que falta com
    # "" mudaria a coleção: um campo que não existia passaria a existir vazio. Aqui
    # a ausência é marcada com None e o decodificador a pula, devolvendo o objeto
    # exatamente como era. None não é valor legítimo em nenhum campo desta base, o
    # que a checagem abaixo garante.
    col = {}
    for k in chaves:
        valores = [f['properties'][k] if k in f['properties'] else None
                   for f in feats]
        if any(v is None and k in f['properties']
               for v, f in zip(valores, feats)):
            raise SystemExit(f'ABORTADO: campo {k!r} tem None como valor legítimo; '
                             f'None é reservado para marcar ausência neste formato')
        distintos = list(dict.fromkeys(valores))
        if len(distintos) / n <= LIMITE_DICIONARIO:
            pos = {v: i for i, v in enumerate(distintos)}
            col[k] = {'dic': distintos, 'i': [pos[v] for v in valores]}
        else:
            col[k] = {'v': valores}
    return {'n': n, 'lon': lon, 'lat': lat, 'col': col}


def expande(c):
    """Inverso de compacta(), em Python. Existe para o autoteste poder provar que
    a ida e a volta devolvem exatamente a coleção original."""
    feats = []
    for i in range(c['n']):
        props = {}
        for k, col in c['col'].items():
            v = col['dic'][col['i'][i]] if 'dic' in col else col['v'][i]
            if v is not None:          # None = o ponto não tem este campo
                props[k] = v
        feats.append({'type': 'Feature',
                      'geometry': {'type': 'Point',
                                   'coordinates': [c['lon'][i], c['lat'][i]]},
                      'properties': props})
    return {'type': 'FeatureCollection', 'features': feats}


if __name__ == '__main__':
    import json
    import sys

    from dados_app import carrega

    d = carrega()
    for nome, colecao in (('inline (index.html)', d['pontos']),
                          ('reuso (arquivo)', d['pontos_reuso'])):
        if not colecao['features']:
            continue
        antes = len(json.dumps(colecao, ensure_ascii=False))
        c = compacta(colecao)
        depois = len(json.dumps(c, ensure_ascii=False))
        # a ida e a volta precisam devolver a MESMA coisa, senão o mapa muda sem
        # ninguém perceber
        volta = expande(c)
        if volta != colecao:
            dif = [i for i, (a, b) in enumerate(zip(volta['features'],
                                                    colecao['features'])) if a != b]
            sys.exit(f'ABORTADO: ida e volta divergem em {len(dif)} pontos; '
                     f'primeiro: {dif[0] if dif else "?"}')
        # o .replace(',', '.') vai SÓ no número; aplicado à frase inteira ele
        # troca também a vírgula da prosa — erro já cometido neste projeto
        print(f'{nome}: {antes/1e6:.2f} MB -> {depois/1e6:.2f} MB '
              f'({100*(1-depois/antes):.0f}% menor, '
              f'{format(c["n"], ",").replace(",", ".")} pontos)')
        dicionarios = [k for k, v in c['col'].items() if 'dic' in v]
        crus = [k for k, v in c['col'].items() if 'v' in v]
        print(f'   dicionário: {", ".join(dicionarios)}')
        print(f'   cru       : {", ".join(crus)}')
