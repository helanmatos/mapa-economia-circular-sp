#!/usr/bin/env python3
"""Prepara, uma única vez, os dados que os quatro temas do app compartilham.

A ideia central: UMA fonte de pontos com todas as classificações já anotadas
(camada de tratamento, material, ciclo biológico, potência). Trocar de tema no
app vira só trocar filtro e cor — nenhum dado é recarregado, e por isso a
navegação entre temas é instantânea.
"""
import json
import os

import duckdb

from enriquece import chave
from maturidade import apura, ELEMENTOS

T_RES = "read_csv('empresas_sp_circular_enriquecido.csv', header=true, all_varchar=true)"
T_EN = "read_csv('energia_biomassa_biogas_enriquecido.csv', header=true, all_varchar=true)"
T_AMP = "read_csv('empresas_sp_ampliacao_enriquecido.csv', header=true, all_varchar=true)"

# ---- Mapa 2: as 5 camadas de tratamento pedidas na reunião ----
CAMADAS = {
    'coleta': {
        'nome': 'Coleta e movimentação',
        'cor': '#1D6FB8',
        'cnaes': ('3811400', '3812200'),
        'desc': 'Coleta de resíduos não-perigosos e perigosos',
    },
    'triagem': {
        'nome': 'Triagem e recuperação',
        'cor': '#00897B',
        'cnaes': ('3831901', '3831999', '3832700', '3839499'),
        'desc': 'Recuperação de materiais para retorno à cadeia produtiva',
    },
    # Ampliação de 21/11/2026. Estas duas camadas ENTRAM no mapa principal porque
    # são infraestrutura da cadeia de resíduo: a logística reversa é o elo que faz
    # o material voltar, e a remanufatura é o destino industrial dele. Reuso e
    # reparo, que são sobre o produto em uso e não sobre o resíduo, ficam em tema
    # próprio — ver REUSO_GRUPOS.
    'logistica_reversa': {
        'nome': 'Logística reversa',
        'cor': '#C2185B',
        'cnaes': ('4687701', '4687702', '4687703'),
        'desc': 'Atacado de resíduos e sucatas — o elo de retorno à indústria',
    },
    'remanufatura': {
        'nome': 'Remanufatura',
        'cor': '#F9A825',
        'cnaes': ('2212900', '2722802', '2950600', '3313902'),
        'desc': 'Pneus, baterias e motores recondicionados (setores da PNRS)',
    },
    'organicos': {
        'nome': 'Orgânicos',
        'cor': '#7CB342',
        'cnaes': ('3839401',),
        'desc': 'Usinas de compostagem',
    },
    'tratamento': {
        'nome': 'Tratamento e disposição',
        'cor': '#E65100',
        'cnaes': ('3821100', '3822000'),
        'desc': 'Tratamento e destinação final',
    },
    'descontaminacao': {
        'nome': 'Descontaminação',
        'cor': '#8E24AA',
        'cnaes': ('3900500',),
        'desc': 'Descontaminação e gestão de resíduos perigosos',
    },
}
CNAE_PARA_CAMADA = {c: k for k, v in CAMADAS.items() for c in v['cnaes']}

# ---- sub-camada de materiais, dentro de "triagem e recuperação" ----
# A reunião pediu metal, plástico, papel, vidro, orgânico e construção civil.
# Só metal e plástico têm CNAE próprio; papel, vidro e construção civil caem
# todos no genérico 3839-4/99 e são indistinguíveis por esta fonte. Em vez de
# fingir uma separação que o dado não sustenta, o terceiro balde é explícito.
MATERIAIS = {
    'metal': {'nome': 'Metal', 'cor': '#546E7A', 'cnaes': ('3831901', '3831999')},
    'plastico': {'nome': 'Plástico', 'cor': '#D81B60', 'cnaes': ('3832700',)},
    'outros': {'nome': 'Papel, vidro, construção civil e outros',
               'cor': '#A1887F', 'cnaes': ('3839499',)},
}
CNAE_PARA_MATERIAL = {c: k for k, v in MATERIAIS.items() for c in v['cnaes']}

# ---- Mapa 3: ciclo biológico ----
CICLOS = {
    'compostagem': {'nome': 'Compostagem', 'cor': '#7CB342',
                    'desc': 'Usinas de compostagem (CNAE 3839-4/01)'},
    'biogas': {'nome': 'Biogás', 'cor': '#00897B',
               'desc': 'Aterro sanitário, resíduos urbanos e dejetos animais'},
    'biomassa': {'nome': 'Biomassa energética', 'cor': '#F9A825',
                 'desc': 'Bagaço de cana, resíduos florestais, licor negro, lenha'},
}

# ---- Mapa 5: reuso (tema próprio, desligado por padrão) ----
# Entra em tema separado por dois motivos: não é infraestrutura de resíduo (não
# conta no índice de maturidade) e, ligado por padrão, competiria visualmente com
# a cadeia que o mapa existe para mostrar.
#
# MUDOU EM 29/11/2026: a camada se chamava "reuso e reparo", tinha 10 CNAEs em
# cinco baldes e 58.647 pontos. A divisão 95 (reparo) saiu por decisão de escopo
# — o escopo do cliente pede "reuso" e nunca menciona reparo (ver REPARO_FORA em
# cnaes_circulares.py). Sobrou a ponta de reuso propriamente dita: recolocar o
# produto em circulação. Um balde só, 14.211 pontos.
REUSO_GRUPOS = {
    'usados': {'nome': 'Comércio de usados e peças recuperadas', 'cor': '#00838F',
               'cnaes': ('4785799', '4530704', '4541207'),
               'desc': 'Varejo de artigos usados e de peças de veículos e motos'},
}
CNAE_PARA_REUSO = {c: k for k, v in REUSO_GRUPOS.items() for c in v['cnaes']}

# ---------------------------------------------------------------- conferências
# As agrupações acima existem para a INTERFACE (cinco baldes legíveis em vez de 10
# CNAEs crus; duas camadas novas no tema Tratamento). Elas repetem CNAEs que já
# estão em cnaes_circulares.py, e repetição sem trava vira divergência: bastaria
# alguém incluir um CNAE lá e esquecer de agrupá-lo aqui para o ponto existir na
# base, não pertencer a nenhum grupo e simplesmente nunca aparecer no mapa — sem
# erro nenhum. As três checagens abaixo transformam isso em falha imediata.
from cnaes_circulares import (LOGISTICA_REVERSA as _LR, REMANUFATURA as _REMAN,
                              REUSO as _REUSO)

_na_ui_reuso = {c for v in REUSO_GRUPOS.values() for c in v['cnaes']}
if _na_ui_reuso != set(_REUSO):
    raise SystemExit(
        f'REUSO_GRUPOS não cobre REUSO: sobra {sorted(_na_ui_reuso - set(_REUSO))}, '
        f'falta {sorted(set(_REUSO) - _na_ui_reuso)}')

_na_ui_lr = set(CAMADAS['logistica_reversa']['cnaes'])
if _na_ui_lr != set(_LR):
    raise SystemExit(f'camada logistica_reversa fora de sincronia com LOGISTICA_REVERSA: '
                     f'{sorted(_na_ui_lr ^ set(_LR))}')

_na_ui_rm = set(CAMADAS['remanufatura']['cnaes'])
if _na_ui_rm != set(_REMAN):
    raise SystemExit(f'camada remanufatura fora de sincronia com REMANUFATURA: '
                     f'{sorted(_na_ui_rm ^ set(_REMAN))}')

# Categorias circulares da ISO 59000 — item 4 do escopo formal.
#
# CORREÇÃO DE 21/11/2026. Até esta data as três últimas apareciam em cinza, com
# zero, e a legenda afirmava que a ausência era o achado — que Reuso, Remanufatura
# e Logística reversa "não têm CNAE próprio na Receita Federal". Isso está errado.
# A afirmação foi conferida contra a tabela oficial de CNAEs e as três TÊM código
# próprio; o que havia era um recorte de 10 CNAEs que cobria só a cadeia de resíduo
# sólido. As três agora têm cor e contagem reais. Ver cnaes_circulares.py para onde
# a linha de inclusão foi traçada e por quê.
CIRCULARES = {
    'Reciclagem': {'nome': 'Reciclagem', 'cor': '#2E7D32'},
    'Valorização energética': {'nome': 'Valorização energética', 'cor': '#F9A825'},
    'Tratamento/disposição': {'nome': 'Tratamento/disposição', 'cor': '#757575'},
    'Bioeconomia': {'nome': 'Bioeconomia', 'cor': '#8D6E63'},
    'Reuso': {'nome': 'Reuso', 'cor': '#5E35B1'},
    'Remanufatura': {'nome': 'Remanufatura', 'cor': '#C2185B'},
    'Logística reversa': {'nome': 'Logística reversa', 'cor': '#00838F'},
}

# Rótulo curto por CNAE, para o popup. Os 10 de resíduo têm texto próprio, mais
# curto que a descrição oficial. Os da ampliação vêm de cnaes_circulares.DESCRICAO,
# que é a MESMA fonte que o filtro de extração lê — assim não há duas listas de
# CNAE podendo discordar sobre o que cada código é.
from cnaes_circulares import (DESCRICAO as _DESC_OFICIAL, AMPLIACAO as _AMPLIACAO,
                              TODOS as _TODOS)

CNAE_DESC = {
    '3811400': 'Coleta de resíduos não-perigosos', '3812200': 'Coleta de resíduos perigosos',
    '3821100': 'Tratamento/disposição não-perigosos', '3822000': 'Tratamento/disposição perigosos',
    '3831901': 'Recuperação de sucata de alumínio', '3831999': 'Recuperação de sucata metálica',
    '3832700': 'Recuperação de materiais plásticos', '3839401': 'Usinas de compostagem',
    '3839499': 'Recuperação de materiais (outros)', '3900500': 'Descontaminação',
}
for _c in sorted(_AMPLIACAO):
    CNAE_DESC[_c] = _DESC_OFICIAL[_c]

# Campos da EMPRESA que o popup usa (ver enriquece.carrega_cadastro)
COLS_CAD = ['razao_social', 'tipo_organizacao', 'porte']


def precisao(status):
    """Quão perto da porta está a coordenada deste ponto. Vai para o popup.

    Até 26/11/2026 o mapa dizia que ponto vindo de CEP tinha "precisão de
    logradouro". Era FALSO, e a medição daquele dia mostrou o tamanho do engano:
    a BrasilAPI devolve o CENTRO DO MUNICÍPIO para quase todo CEP — 45.264 CEPs
    da base caem em 880 coordenadas, e os 12.025 CEPs da capital devolvem todos
    a Praça da Sé. Dizer "logradouro" ali era prometer uma precisão que o dado
    nunca teve.

    São três níveis de verdade diferentes, e o popup precisa separá-los:
      'num'  endereço completo achado no Nominatim — a porta
      'rua'  só o logradouro foi achado (coleta de 27/11/2026 nas 58 mil
             oficinas de reuso) — a rua certa, o número não
      'area' nada foi achado e sobrou o CEP, consultado no PRÓPRIO Nominatim
             (cep_aproximado): o ponto é o centro da área que o OSM conhece para
             aquele CEP — 1.062 pontos em 527 coordenadas, resolução de verdade,
             embora 76% deles sejam CEP geral de município e aí caiam na cidade
      'cep'  nada foi achado e sobrou o CEP de uma API de CEP (BrasilAPI,
             AwesomeAPI): esse é o centro do MUNICÍPIO, e continua sendo mesmo
             quando o CEP é de uma rua só — 2.578 pontos em 385 coordenadas
    """
    s = status or ''
    if s.startswith('endereco'):
        return 'num'
    if s.startswith('logradouro'):
        return 'rua'
    if s == 'cep_aproximado':
        return 'area'
    if s.startswith('cep'):
        return 'cep'
    return ''


def props_empresa(d):
    """Nome exibido + dados da empresa, prontos para o popup.

    A razão social resolve o maior buraco do popup: nome_fantasia está vazio em
    79% dos estabelecimentos, e até 21/11/2026 esses pontos abriam como
    "(sem nome fantasia)". A razão social está preenchida em 100% da base.

    `razao` só é gravada quando difere do nome exibido — repetir a mesma string em
    duas propriedades em 15 mil pontos engorda o GeoJSON sem dizer nada a mais.
    """
    fantasia = (d.get('nome_fantasia') or '').strip()
    razao = (d.get('razao_social') or '').strip()
    nome = fantasia or razao or '(sem nome)'
    return {
        'nome': nome,
        'razao': razao if razao and razao != nome else '',
        'tipo': d.get('tipo_organizacao') or '',
        'porte': d.get('porte') or '',
    }


def carrega(con=None):
    con = con or duckdb.connect()
    mat = apura(con)

    # ---------- pontos: uma fonte para todos os temas ----------
    feats = []
    cols_res = ['nome_fantasia', 'cnae_principal', 'tipo_logradouro', 'logradouro', 'numero',
                'bairro', 'municipio', 'latitude', 'longitude', 'geocode_status',
                'regiao_administrativa', 'categoria_circular'] + COLS_CAD
    for r in con.sql(f"SELECT {', '.join(cols_res)} FROM {T_RES} "
                     f"WHERE latitude != '' AND longitude != ''").fetchall():
        d = dict(zip(cols_res, r))
        cnae = d['cnae_principal']
        feats.append({
            'type': 'Feature',
            'geometry': {'type': 'Point',
                         'coordinates': [float(d['longitude']), float(d['latitude'])]},
            'properties': {
                'setor': 'residuos',
                'cnae': cnae,
                'circular': d['categoria_circular'] or '',
                'camada': CNAE_PARA_CAMADA.get(cnae, ''),
                'material': CNAE_PARA_MATERIAL.get(cnae, ''),
                # compostagem é o único CNAE de resíduos que entra no ciclo biológico
                'ciclo': 'compostagem' if cnae == '3839401' else '',
                **props_empresa(d),
                'detalhe': CNAE_DESC.get(cnae, ''),
                'endereco': (f"{d['tipo_logradouro']} {d['logradouro']}, {d['numero']} - "
                             f"{d['bairro']}, {d['municipio']}"),
                'municipio': d['municipio'],
                'aprox': precisao(d['geocode_status']),
                'ra': d['regiao_administrativa'] or '',
                'municipio_norm': chave(d['municipio']),
                'mw': 0,
            },
        })

    cols_en = ['nome', 'categoria_energia', 'combustivel_detalhe', 'municipio', 'latitude',
               'longitude', 'potencia_outorgada_kw', 'proprietario', 'regiao_administrativa',
               'categoria_circular']
    for r in con.sql(f"SELECT {', '.join(cols_en)} FROM {T_EN}").fetchall():
        d = dict(zip(cols_en, r))
        ciclo = 'biogas' if d['categoria_energia'] == 'Biogás' else 'biomassa'
        mw = round(float(d['potencia_outorgada_kw']) / 1000, 2)
        feats.append({
            'type': 'Feature',
            'geometry': {'type': 'Point',
                         'coordinates': [float(d['longitude']), float(d['latitude'])]},
            'properties': {
                'setor': 'energia',
                'cnae': '',
                'circular': d['categoria_circular'] or '',
                # usinas de energia contam como "orgânicos" na leitura de tratamento
                'camada': 'organicos',
                'material': '',
                'ciclo': ciclo,
                'nome': d['nome'],
                # a fonte da ANEEL não traz CNPJ, logo não tem natureza jurídica
                # nem porte; as chaves existem para o popup não precisar testar
                'razao': '', 'tipo': '', 'porte': '',
                'detalhe': d['combustivel_detalhe'],
                'endereco': d['municipio'],
                'municipio': d['municipio'],
                # a ANEEL traz coordenada própria da usina (239 usinas em 233
                # pontos distintos), então não há aproximação a declarar
                'aprox': '',
                'ra': d['regiao_administrativa'] or '',
                'municipio_norm': chave(d['municipio']),
                'mw': mw,
                'proprietario': d['proprietario'] or '',
            },
        })


    # ---------- ampliação: reuso, remanufatura e logística reversa ----------
    # Dois destinos diferentes, de propósito (ver monta_ampliacao.py):
    #   logística reversa + remanufatura -> entram no `feats`, que vai inline no
    #       HTML e aparece no tema Tratamento como camada combinável;
    #   reuso -> vai para `feats_reuso`, gravado em arquivo .geojson separado e
    #       baixado só quando o usuário abre o tema. São 60 mil pontos: inline
    #       dobrariam o tamanho da página para quem nunca vai abrir esse tema.
    feats_reuso = []
    cols_amp = ['nome_fantasia', 'cnae_principal', 'tipo_logradouro', 'logradouro',
                'numero', 'bairro', 'municipio', 'latitude', 'longitude',
                'geocode_status', 'regiao_administrativa', 'categoria_circular',
                'camada'] + COLS_CAD
    if os.path.exists('empresas_sp_ampliacao_enriquecido.csv'):
        for r in con.sql(f"SELECT {', '.join(cols_amp)} FROM {T_AMP} "
                         f"WHERE latitude != '' AND longitude != ''").fetchall():
            d = dict(zip(cols_amp, r))
            cnae = d['cnae_principal']
            # TRAVA DE RECORTE, obrigatória: o CSV da ampliação foi extraído com a
            # lista de CNAEs de 21/11/2026 e continua trazendo os que saíram depois
            # (a divisão 95 de reparo, 44.436 linhas). Sem este filtro eles não
            # desapareceriam — cairiam no `else` abaixo e entrariam no NÚCLEO, que
            # é a base de resíduos, inflando-a de 24.171 para 68.607 sem erro
            # nenhum. Quem manda no recorte é cnaes_circulares, nunca o CSV.
            if cnae not in _TODOS:
                continue
            grupo = CNAE_PARA_REUSO.get(cnae, '')
            comum = {
                'cnae': cnae,
                'reuso': grupo,
                **props_empresa(d),
                'endereco': (f"{d['tipo_logradouro']} {d['logradouro']}, {d['numero']} - "
                             f"{d['bairro']}, {d['municipio']}"),
                'municipio': d['municipio'],
                'aprox': precisao(d['geocode_status']),
                'ra': d['regiao_administrativa'] or '',
            }
            if grupo:
                # PROPRIEDADES ENXUTAS para os 60 mil pontos de reuso. O arquivo é
                # baixado pela rede, então cada campo constante repetido 60 mil vezes
                # custa megabytes de verdade: 'setor', 'circular', 'camada',
                # 'material', 'ciclo' e 'mw' seriam sempre o mesmo valor, e 'detalhe'
                # é a descrição do CNAE, que o próprio CNAE já determina — o mapa a
                # reconstrói no navegador a partir de uma tabela de 28 entradas.
                # Isso tira cerca de 10 MB do arquivo.
                props = comum
            else:
                props = {
                    'setor': 'ampliacao',
                    'circular': d['categoria_circular'] or '',
                    # no tema Tratamento, só logística reversa e remanufatura têm
                    # camada; os de reuso ficam de fora e nenhum filtro os pega
                    'camada': CNAE_PARA_CAMADA.get(cnae, ''),
                    'material': '',
                    'ciclo': '',
                    'detalhe': CNAE_DESC.get(cnae, ''),
                    'municipio_norm': chave(d['municipio']),
                    'mw': 0,
                    **comum,
                }
            f = {'type': 'Feature',
                 'geometry': {'type': 'Point',
                              'coordinates': [float(d['longitude']), float(d['latitude'])]},
                 'properties': props}
            (feats_reuso if grupo else feats).append(f)

    # ---------- empresas que NÃO entraram no mapa (sem coordenada) ----------
    # Elas existem na base e a região "vazia" pode ser artefato disso. Em vez de só
    # avisar que somem, o app lista quais são — 83% não têm nome fantasia, então o
    # CNPJ e o endereço é que tornam a lista utilizável (dá para conferir na Receita
    # ou corrigir a mão).
    # o CEP entra para que se possa distinguir os dois motivos de um
    # estabelecimento ficar fora do mapa: CEP sem coordenada em fonte nenhuma, ou
    # coordenada de CEP descartada por cair fora do polígono do município
    cols_nc = ['cnpj', 'nome_fantasia', 'cnae_principal', 'tipo_logradouro', 'logradouro',
               'numero', 'bairro', 'municipio', 'regiao_administrativa', 'geocode_status',
               'cep']
    # As DUAS bases do mapa principal entram aqui. Até 27/11/2026 só a de resíduos
    # entrava, e os estabelecimentos de logística reversa e remanufatura que
    # ficaram sem coordenada sumiam da contabilidade em vez de aparecerem como
    # lacuna declarada — que é exatamente o que esta lista existe para evitar.
    _consulta_nc = (
        f"SELECT {', '.join(cols_nc)} FROM {T_RES} WHERE latitude IS NULL "
        f"UNION ALL "
        f"SELECT {', '.join(cols_nc)} FROM {T_AMP} WHERE latitude IS NULL "
        f"  AND camada IN ('logistica_reversa', 'remanufatura') "
        f"ORDER BY regiao_administrativa, municipio, cnpj")
    sem_coord = []
    for r in con.sql(_consulta_nc).fetchall():
        d = dict(zip(cols_nc, r))
        cnpj = (d['cnpj'] or '').zfill(14)
        endereco = ' '.join(x for x in [d['tipo_logradouro'], d['logradouro']] if x)
        if d['numero']:
            endereco += f", {d['numero']}"
        if d['bairro']:
            endereco += f" - {d['bairro']}"
        sem_coord.append({
            'cnpj': f'{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}',
            'nome': d['nome_fantasia'] or '',
            'atividade': CNAE_DESC.get(d['cnae_principal'], d['cnae_principal'] or ''),
            'endereco': endereco or '(endereço não informado)',
            'municipio': d['municipio'] or '',
            'ra': d['regiao_administrativa'] or '',
            'municipio_norm': chave(d['municipio']),
            'cep': d['cep'] or '',
            # 'falhou' = o OSM não achou o endereço; 'fora' = geocodificou fora de SP
            'motivo': 'fora' if d['geocode_status'] == 'fora_dos_limites_sp' else 'falhou',
        })

    # ---------- contagens que o painel exibe ----------
    conta_camada = {k: 0 for k in CAMADAS}
    conta_material = {k: 0 for k in MATERIAIS}
    conta_ciclo = {k: 0 for k in CICLOS}
    conta_circular = {k: 0 for k in CIRCULARES}
    conta_reuso = {k: 0 for k in REUSO_GRUPOS}
    mw_ciclo = {k: 0.0 for k in CICLOS}
    # os dois conjuntos são contados juntos aqui: a legenda de categoria da ISO é a
    # mesma nos dois temas, e deixar o reuso fora dela traria de volta o "zero de
    # propósito" que esta versão corrige
    # os pontos de reuso vêm com propriedades enxutas e não têm camada/material/
    # ciclo/circular; por isso tudo aqui é .get(), não indexação
    for f in feats + feats_reuso:
        p = f['properties']
        if p.get('camada'):
            conta_camada[p['camada']] += 1
        if p.get('material'):
            conta_material[p['material']] += 1
        if p.get('ciclo'):
            conta_ciclo[p['ciclo']] += 1
            mw_ciclo[p['ciclo']] += p.get('mw', 0)
        if p.get('circular') in conta_circular:
            conta_circular[p['circular']] += 1
        elif p.get('reuso'):
            # reuso não carrega a categoria da ISO: ela é constante e vem do grupo
            conta_circular['Reuso'] += 1
        if p.get('reuso'):
            conta_reuso[p['reuso']] += 1

    return {
        'maturidade': mat,
        'pontos': {'type': 'FeatureCollection', 'features': feats},
        'pontos_reuso': {'type': 'FeatureCollection', 'features': feats_reuso},
        'conta_camada': conta_camada,
        'conta_reuso': conta_reuso,
        'conta_material': conta_material,
        'conta_ciclo': conta_ciclo,
        'conta_circular': conta_circular,
        'sem_coordenada': sem_coord,
        'mw_ciclo': {k: round(v, 1) for k, v in mw_ciclo.items()},
    }


if __name__ == '__main__':
    d = carrega()
    print(f"pontos: {len(d['pontos']['features'])}")
    print(f"reuso     : {len(d['pontos_reuso']['features'])} (arquivo separado)")
    print('camadas   :', d['conta_camada'])
    print('grupos reuso:', d['conta_reuso'])
    print('materiais :', d['conta_material'])
    print('ciclos    :', d['conta_ciclo'])
    print('circular  :', d['conta_circular'])
    print('sem coord :', len(d['sem_coordenada']), '| com nome:',
          sum(1 for x in d['sem_coordenada'] if x['nome']))
    print('MW        :', d['mw_ciclo'])
