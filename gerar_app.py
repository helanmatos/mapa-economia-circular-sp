#!/usr/bin/env python3
"""Gera o app unificado do Mapa da Economia Circular — SP.

Cinco temas numa página só, compartilhando a mesma fonte de dados:
  1. Hub Circular   — maturidade por RA -> município -> empresas (drill-down)
  2. Tratamento     — 7 camadas combináveis + sub-camada de materiais
  3. Ciclo biológico— compostagem, biogás e biomassa, dimensionados por potência
  4. Reuso — comércio de usados e peças recuperadas (carregado sob demanda)
  5. Contexto       — população, densidade e IDH por município

O tema 4 é a exceção à regra "nenhum dado é recarregado": seus 60 mil pontos
ficam num .geojson separado, baixado na primeira vez que o tema é aberto. Inline
eles dobrariam o tamanho da página para todo mundo, inclusive para quem nunca
abre esse tema.

Trocar de tema não recarrega dado nenhum: as camadas do MapLibre já estão
montadas sobre as mesmas fontes e o que muda é filtro, cor e visibilidade.
Por isso a transição é instantânea e o enquadramento do mapa é preservado.
"""
import json
import os

import duckdb

from dados_app import (CAMADAS, CNAE_DESC, MATERIAIS, CICLOS, CIRCULARES,
                      REUSO_GRUPOS, carrega)
from compacta_pontos import compacta
from icones import confere as confere_icones, simbolos, use as ic
from maturidade import NIVEL_INFO, CLASSE_INFO, ESTAGIO_INFO, ESTAGIOS, PALETA

SAIDA = 'index.html'
SAIDA_REUSO = 'pontos_ampliacao.json'
# O CSS do MapLibre vai EMBUTIDO, não por <link>. Páginas servidas sob uma CSP
# restritiva — o Artifact do claude.ai é uma — liberam script de alguns CDNs mas
# bloqueiam folha de estilo de qualquer origem externa, e sem aviso: os controles
# de zoom e os popups apareceriam sem estilo nenhum. O arquivo é versionado em
# vendor/ para o build não depender da rede nem de o unpkg estar no ar.
CSS_MAPLIBRE = 'vendor/maplibre-gl-4.7.1.css'
GEOJSON_RA = 'geo_cache/regioes_administrativas.geojson'
CONTEXTO_CSV = 'contexto_municipios.csv'
AREA_CSV = 'area_municipios.csv'
INDUSTRIA_CSV = 'industria_municipios.csv'

con = duckdb.connect()
D = carrega(con)
mat = D['maturidade']
geojson_mun = mat['geojson_mun']
niveis_por_ra = mat['niveis_por_ra']

# ---------- Regiões Administrativas ----------
from maturidade import ELEMENTOS, calcula_nivel, elementos_faltando, pinta, estagio

T_RES = "read_csv('empresas_sp_circular_enriquecido.csv', header=true, all_varchar=true)"
T_EN = "read_csv('energia_biomassa_biogas_enriquecido.csv', header=true, all_varchar=true)"

por_elemento_ra = con.sql(f"""
    SELECT regiao_administrativa,
      sum(CASE WHEN cnae_principal IN {ELEMENTOS['coleta']} THEN 1 ELSE 0 END) coleta,
      sum(CASE WHEN cnae_principal IN {ELEMENTOS['reciclagem']} THEN 1 ELSE 0 END) reciclagem,
      sum(CASE WHEN cnae_principal IN {ELEMENTOS['tratamento_disposicao']} THEN 1 ELSE 0 END) tratamento,
      sum(CASE WHEN cnae_principal IN {ELEMENTOS['organicos_cnpj']} THEN 1 ELSE 0 END) organicos_compost,
      count(*) total_residuos
    FROM {T_RES} WHERE latitude != '' AND regiao_administrativa != '' GROUP BY 1
""").fetchall()
dados_ra = {r[0]: dict(zip(['coleta', 'reciclagem', 'tratamento', 'organicos_compost',
                            'total_residuos'], r[1:])) for r in por_elemento_ra}
energia_por_ra = dict(con.sql(f"SELECT regiao_administrativa, count(*) FROM {T_EN} "
                              f"WHERE regiao_administrativa != '' GROUP BY 1").fetchall())

geojson_ra = json.load(open(GEOJSON_RA, encoding='utf-8'))
for feat in geojson_ra['features']:
    ra = feat['properties']['regiao_administrativa']
    d = dados_ra.get(ra, {'coleta': 0, 'reciclagem': 0, 'tratamento': 0,
                          'organicos_compost': 0, 'total_residuos': 0})
    n_energia = energia_por_ra.get(ra, 0)
    organicos = d['organicos_compost'] + n_energia
    cor_ra = pinta(niveis_por_ra.get(ra, [0]), ra=True)
    est_ra = estagio(d['coleta'], d['reciclagem'], d['tratamento'], organicos)
    est_mun = mat['estagios_por_ra'].get(ra, [])
    feat['properties'].update({
        'coleta': d['coleta'], 'reciclagem': d['reciclagem'], 'tratamento': d['tratamento'],
        'organicos': organicos, 'total_iniciativas': d['total_residuos'] + n_energia,
        'faltando': elementos_faltando(d['coleta'], d['reciclagem'], d['tratamento'], organicos),
        'servicos_presentes': calcula_nivel(d['coleta'], d['reciclagem'], d['tratamento'], organicos),
        'estagio': est_ra,
        'estagio_nome': ESTAGIO_INFO[est_ra][0],
        'dist_estagio': [sum(1 for e in est_mun if e == k) for k in ESTAGIOS],
        **cor_ra,
    })

# ---------- contexto socioeconômico (opcional) ----------
TEM_CONTEXTO = os.path.exists(CONTEXTO_CSV)
if TEM_CONTEXTO:
    import csv
    # join por CÓDIGO IBGE de 7 dígitos, não por nome: é o mesmo identificador na
    # malha, na API do IBGE e no Ipeadata, então não há como perder município por
    # acento ou grafia — foi assim que 105 usinas sumiram antes
    ctx = {}
    with open(CONTEXTO_CSV, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            ctx[row['cod_ibge']] = row

    def _num(v, conv):
        return conv(v) if v not in (None, '') else None

    achou = 0
    for feat in geojson_mun['features']:
        c = ctx.get(feat['properties']['codarea'])
        if c:
            achou += 1
        c = c or {}
        feat['properties']['populacao'] = _num(c.get('populacao'), int)
        feat['properties']['idhm'] = _num(c.get('idhm'), float)
        feat['properties']['idhm_renda'] = _num(c.get('idhm_renda'), float)
        feat['properties']['idhm_educacao'] = _num(c.get('idhm_educacao'), float)
        feat['properties']['idhm_longevidade'] = _num(c.get('idhm_longevidade'), float)
        feat['properties']['ano_populacao'] = c.get('ano_populacao', '')
        feat['properties']['ano_idhm'] = c.get('ano_idhm', '')

    # Densidade populacional — camada pedida no item 9 do escopo. A area sai da
    # propria malha (area_municipios.py), nao de download: a tabela de areas do
    # IBGE respondeu 500 em 21/11/2026 e a malha ja carrega a geometria.
    _area = {}
    if os.path.exists(AREA_CSV):
        with open(AREA_CSV, encoding='utf-8') as f:
            _area = {r['cod_ibge']: r for r in csv.DictReader(f)}
    for feat in geojson_mun['features']:
        a_ = _area.get(feat['properties']['codarea'], {})
        feat['properties']['area_km2'] = _num(a_.get('area_km2'), float)
        feat['properties']['densidade'] = _num(a_.get('densidade_hab_km2'), float)
    # Polos industriais — item 9 do escopo, junto com densidade. Pessoal ocupado na
    # indústria de transformação (CEMPRE/IBGE), não contagem de CNPJ: pondera por
    # emprego, e por isso uma metalúrgica de 3 mil funcionários não vale o mesmo que
    # um MEI. Ver extrai_industria.py.
    #
    # SIGILO: onde o IBGE suprime o valor, a propriedade fica None e o mapa pinta de
    # cinza "sem dado" — nunca de zero. Município sob sigilo tem indústria; o que
    # falta é a permissão de publicar o número.
    _ind = {}
    if os.path.exists(INDUSTRIA_CSV):
        with open(INDUSTRIA_CSV, encoding='utf-8') as f:
            _ind = {r['codigo_ibge']: r for r in csv.DictReader(f)}
    for feat in geojson_mun['features']:
        i_ = _ind.get(feat['properties']['codarea'], {})
        feat['properties']['industria_po'] = _num(i_.get('pessoal_ocupado'), int)
        feat['properties']['industria_ul'] = _num(i_.get('unidades_locais'), int)
        feat['properties']['industria_sigilo'] = i_.get('sigilo') == 'sim'
    _sig = sum(1 for f in geojson_mun['features'] if f['properties']['industria_sigilo'])
    print(f'contexto: {achou} de {len(geojson_mun["features"])} municípios casados'
          f' | área/densidade: {len(_area)}'
          f' | indústria: {len(_ind)} ({_sig} sob sigilo)')
else:
    for feat in geojson_mun['features']:
        for campo in ('populacao', 'idhm', 'idhm_renda', 'idhm_educacao',
                      'idhm_longevidade', 'area_km2', 'densidade',
                      'industria_po', 'industria_ul'):
            feat['properties'][campo] = None
        feat['properties']['industria_sigilo'] = False

# ---------- fontes oficiais de resíduos (CETESB, SINISA, SINIR) ----------
# Estas três chegaram depois do período eleitoral, em que os portais estavam
# parados pelo defeso (Lei 9.504/1997, art. 73, VI, "b"). Medem o que a base de
# CNPJ não mede: a massa de resíduo que cada município gera e onde ela vai
# (CETESB, fiscalização estadual), o serviço público de coleta e o quanto volta
# como material (SINISA, declaração municipal) e as organizações de catadoras e
# catadores (SINIR, cadastro nacional).
#
# O join é sempre por CÓDIGO IBGE, nunca por nome: o SINISA grafa "Aparecida D
# Oeste" onde o IBGE usa apóstrofo e escreve Florínia onde o IBGE registra
# Florínea. Oito municípios se perdiam casando por nome.
CETESB_CSV, SINISA_CSV, COOPS_CSV = ('cetesb_rsu_iqr.csv', 'sinisa_residuos.csv',
                                     'catadores_sp.csv')
TEM_RESIDUOS = all(os.path.exists(f) for f in (CETESB_CSV, SINISA_CSV, COOPS_CSV))

CAMPOS_RESIDUOS = ('rsu_t_dia', 'iqr_2025', 'dispoe_em', 'cobertura_seletiva',
                   'recuperacao_total', 'respondeu_sinisa', 'cooperativas')
geojson_coops = {'type': 'FeatureCollection', 'features': []}

if TEM_RESIDUOS:
    import csv as _csv

    from enriquece import chave as _chave

    def _f(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    # a CETESB não traz código IBGE; casamos pelo nome normalizado do município,
    # que o extrator já conferiu contra os 645 da base oficial, e traduzimos para
    # código usando o próprio arquivo de contexto
    _nome_para_cod = {}
    with open(CONTEXTO_CSV, encoding='utf-8') as f:
        for row in _csv.DictReader(f):
            _nome_para_cod[_chave(row['municipio'])] = row['cod_ibge']

    cetesb = {}
    with open(CETESB_CSV, encoding='utf-8') as f:
        for row in _csv.DictReader(f):
            cod = _nome_para_cod.get(row['municipio_norm'])
            if cod:
                cetesb[cod] = row

    sinisa = {}
    with open(SINISA_CSV, encoding='utf-8') as f:
        for row in _csv.DictReader(f):
            sinisa[str(row['cod_ibge'])] = row

    coops_por_cod = {}
    with open(COOPS_CSV, encoding='utf-8') as f:
        for row in _csv.DictReader(f):
            coops_por_cod.setdefault(str(row['cod_ibge']), []).append(row)
            # 'fora' = coordenada que caiu fora do estado; não vira ponto no mapa
            if row['coordenada'] == 'fora' or not row['latitude']:
                continue
            geojson_coops['features'].append({
                'type': 'Feature',
                'geometry': {'type': 'Point',
                             'coordinates': [_f(row['longitude']), _f(row['latitude'])]},
                'properties': {
                    'nome': row['nome'], 'municipio': row['municipio'],
                    'cnpj': row['cnpj'], 'forma': row['forma_juridica'],
                    'ano': row['ano_criacao'],
                    'associados': _f(row['associados']),
                    'materiais': row['materiais'].replace('|', ', '),
                    'beneficiamento': row['beneficiamento'].replace('|', ', '),
                    'atende': row['municipios_atendidos'].replace('|', ', '),
                    'log_reversa': row['apoio_log_reversa'],
                    'credito_lr': row['credito_log_reversa'],
                    # a massa declarada é suspeita em 12 das 212 organizações
                    # (erro de unidade: kg informado como tonelada), então o
                    # popup só mostra o número quando ele passa no teste
                    'capacidade': (_f(row['capacidade_ton_mes'])
                                   if row['massa_suspeita'] == 'nao' else None),
                    'coordenada': row['coordenada'],
                },
            })

    achou_res = 0
    for feat in geojson_mun['features']:
        cod = feat['properties']['codarea']
        c, si = cetesb.get(cod, {}), sinisa.get(cod, {})
        if c or si:
            achou_res += 1
        pr = feat['properties']
        pr['rsu_t_dia'] = _f(c.get('rsu_t_dia'))
        pr['iqr_2025'] = _f(c.get('iqr_2025'))
        pr['dispoe_em'] = c.get('dispoe_em', '')
        pr['cobertura_seletiva'] = _f(si.get('cobertura_coleta_seletiva_pct'))
        pr['recuperacao_total'] = _f(si.get('recuperacao_total_pct'))
        pr['respondeu_sinisa'] = si.get('respondeu', '')
        pr['cooperativas'] = len(coops_por_cod.get(cod, []))
    print(f'resíduos: {achou_res} de {len(geojson_mun["features"])} municípios casados'
          f' | cooperativas no mapa: {len(geojson_coops["features"])}')
else:
    for feat in geojson_mun['features']:
        for campo in CAMPOS_RESIDUOS:
            feat['properties'][campo] = None if campo != 'cooperativas' else 0

print(f"RAs: {len(geojson_ra['features'])} | Municípios: {len(geojson_mun['features'])} "
      f"| Pontos: {len(D['pontos']['features'])} | contexto: {TEM_CONTEXTO}")

# ---------- expressões de cor ----------
match_classe = ['match', ['get', 'classe']]
for n, (_desc, cor) in NIVEL_INFO.items():
    match_classe += [n, cor]
match_classe.append('#999999')

match_estagio = ['match', ['get', 'estagio']]
for k, (_nome, _d, cor) in ESTAGIO_INFO.items():
    match_estagio += [k, cor]
match_estagio.append('#999999')

match_camada = ['match', ['get', 'camada']]
for k, v in CAMADAS.items():
    match_camada += [k, v['cor']]
match_camada.append('#999999')

match_material = ['match', ['get', 'material']]
for k, v in MATERIAIS.items():
    match_material += [k, v['cor']]
match_material.append('#999999')

match_circular = ['match', ['get', 'circular']]
for k, v in CIRCULARES.items():
    match_circular += [k, v['cor']]
match_circular.append('#999999')

match_ciclo = ['match', ['get', 'ciclo']]
for k, v in CICLOS.items():
    match_ciclo += [k, v['cor']]
match_ciclo.append('#999999')

match_reuso = ['match', ['get', 'reuso']]
for k, v in REUSO_GRUPOS.items():
    match_reuso += [k, v['cor']]
match_reuso.append('#999999')

# Tipo de organização e porte — item 5 do escopo ("Tipo" e "Escala"), que até
# 21/11/2026 não tinha como ser respondido porque a base de estabelecimentos não
# traz natureza jurídica. Ver tipo_organizacao.py.
#
# 'Privada' recebe um cinza-azulado de fundo de propósito: são 99,5% dos pontos, e
# o que o mapa precisa destacar é a minoria — as 356 cooperativas (forma jurídica
# da maioria das organizações de catadores) e os 66 do terceiro setor.
TIPOS = {
    'Cooperativa': '#D81B60',
    'Terceiro setor': '#8E24AA',
    'Pública': '#1565C0',
    'Privada': '#90A4AE',
    'Pessoa física': '#A1887F',
    'Não informado': '#CFD8DC',
}
match_tipo = ['match', ['get', 'tipo']]
for k, c in TIPOS.items():
    match_tipo += [k, c]
match_tipo.append('#CFD8DC')

# escala sequencial: a cor escurece com o tamanho da empresa
PORTES = {
    'Microempresa': '#C5E1A5',
    'Empresa de pequeno porte': '#66BB6A',
    'Demais': '#1B5E20',
    'Não informado': '#CFD8DC',
}
match_porte = ['match', ['get', 'porte']]
for k, c in PORTES.items():
    match_porte += [k, c]
match_porte.append('#CFD8DC')


def item_legenda(cor, texto, extra='', chave=None):
    """Item de legenda. Com `chave`, troca o quadradinho de cor pelo pictograma
    do tipo — é aqui que quem vê o mapa aprende o que cada ícone significa."""
    marca = (f'<span class="sw-ic" style="background:{cor}">{ic(chave)}</span>'
             if chave and ic(chave)
             else f'<span class="sw" style="background:{cor}"></span>')
    return f'<div class="leg-item">{marca}<span class="leg-txt">{texto}{extra}</span></div>'


leg_classe = ''.join(item_legenda(cor, f'<b>{n}</b> · {desc}')
                     for n, (desc, cor) in sorted(CLASSE_INFO.items(), reverse=True))
leg_nivel = ''.join(item_legenda(cor, f'<b>{n}</b> · {desc}')
                    for n, (desc, cor) in sorted(NIVEL_INFO.items(), reverse=True))
leg_estagio = ''.join(item_legenda(cor, f'<b>{nome}</b><span class="leg-sub">{desc}</span>')
                      for k, (nome, desc, cor) in
                      sorted(ESTAGIO_INFO.items(), key=lambda x: -ESTAGIOS.index(x[0])))

def milhar(n):
    """Formata o milhar SEM tocar na pontuação do texto ao redor. Encadear
    .replace(',', '.') numa f-string inteira troca também as vírgulas da prosa —
    "Bagaço de cana, resíduos florestais" virava "Bagaço de cana. resíduos florestais"."""
    return f'{n:,}'.replace(',', '.')


def bloco_chk(attr, itens, contagens, com_desc=True):
    saida = []
    for k, v in itens.items():
        desc = (f'<span class="leg-sub">{v["desc"]}</span>'
                if com_desc and v.get('desc') else '')
        marca = (f'<span class="sw-ic" style="background:{v["cor"]}">{ic(k)}</span>'
                 if ic(k) else f'<span class="sw" style="background:{v["cor"]}"></span>')
        saida.append(
            f'<label class="chk"><input type="checkbox" data-{attr}="{k}" checked>'
            f'{marca}'
            f'<span class="chk-txt"><b>{v["nome"]}</b>{desc}</span>'
            f'<span class="cnt">{milhar(contagens[k])}</span></label>')
    return ''.join(saida)


chk_camadas = bloco_chk('camada', CAMADAS, D['conta_camada'])
chk_materiais = bloco_chk('material', MATERIAIS, D['conta_material'], com_desc=False)
chk_ciclos = bloco_chk('ciclo', CICLOS, D['conta_ciclo'])
chk_reuso = bloco_chk('reuso', REUSO_GRUPOS, D['conta_reuso'])

# os pins do hub usam a mesma cor das camadas do Mapa 2 — a legenda tem que existir
# tambem no hub, senao o usuario ve pontos coloridos sem saber o que significam
leg_pins = ''.join(item_legenda(v['cor'], v['nome'], chave=k)
                   for k, v in CAMADAS.items())

# ---------- cruzamento maturidade x contexto (o pedido da reunião) ----------
import math
import statistics as _st


def _pearson(xs, ys):
    mx, my = _st.mean(xs), _st.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5
    return num / den if den else 0.0


cruz = None
if TEM_CONTEXTO:
    _l = [(f['properties']['idhm'], f['properties']['populacao'], f['properties']['nivel'])
          for f in geojson_mun['features']
          if f['properties'].get('idhm') and f['properties'].get('populacao')]
    _idhm = [x[0] for x in _l]
    _logpop = [math.log10(max(x[1], 1)) for x in _l]
    _niv = [x[2] for x in _l]
    cruz = {
        'r_idhm': _pearson(_idhm, _niv),
        'r_pop': _pearson(_logpop, _niv),
        # a correlacao publicada e com o LOG da populacao. Sobre o valor cru da
        # 0,17: apresentar 0,69 como "correlacao com a populacao" sem dizer isso
        # engana, porque o 0,44 do IDHM e sobre o valor cru.
        'r_pop_bruta': _pearson([x[1] for x in _l], _niv),
        'pop_med_n0': int(_st.median([x[1] for x in _l if x[2] == 0])),
        'pop_med_n4': int(_st.median([x[1] for x in _l if x[2] == 4])),
        'idhm_med_n0': _st.mean([x[0] for x in _l if x[2] == 0]),
        'idhm_med_n4': _st.mean([x[0] for x in _l if x[2] == 4]),
    }
    print(f"cruzamento: r(IDHM)={cruz['r_idhm']:+.3f} r(log pop)={cruz['r_pop']:+.3f}")

# CORREÇÃO DE 21/11/2026. Esta legenda dizia que Reuso, Remanufatura e Logística
# reversa apareciam "com zero de propósito" porque não teriam CNAE próprio na
# Receita Federal. Conferido contra a tabela oficial de CNAEs: têm. As três agora
# mostram contagem real.
#
# Reuso é contado aqui mas NÃO é desenhado neste tema (são 60 mil pontos, que vivem
# no tema próprio). A legenda diz onde eles estão em vez de mostrar um número que
# não corresponde ao que está na tela.
ONDE_VER = {
    'Reuso': 'no tema <b>Reuso</b>',
}
leg_circular = ''.join(
    item_legenda(v['cor'],
                 f"{v['nome']}<span class=\"leg-sub\">"
                 + f"{milhar(D['conta_circular'][k])} iniciativas"
                 + (f" · {ONDE_VER[k]}" if k in ONDE_VER else "")
                 + "</span>")
    for k, v in CIRCULARES.items())

leg_tipo = ''.join(
    item_legenda(c, k) for k, c in TIPOS.items())
leg_porte = ''.join(
    item_legenda(c, k) for k, c in PORTES.items())

# Todo tipo de atividade precisa ter pictograma; sem esta checagem, uma camada
# nova renderizaria um disco vazio no popup — que não dá erro, só fica errado.
confere_icones(CAMADAS, CICLOS, REUSO_GRUPOS)

# Cor do pictograma = a MESMA cor da categoria no mapa e na legenda. O ícone
# reforça a leitura existente em vez de criar um código visual paralelo.
COR_TIPO = {}
for _grupo in (CAMADAS, CICLOS, REUSO_GRUPOS):
    COR_TIPO.update({k: v['cor'] for k, v in _grupo.items()})

mw_total = round(sum(D['mw_ciclo'].values()), 1)

# Números que a prosa dos painéis cita. Calculados aqui para não existir a versão
# em que o texto afirma um valor e o mapa mostra outro.
_props_mun = [f['properties'] for f in geojson_mun['features']]
PO_IND = sum(p['industria_po'] or 0 for p in _props_mun)
UL_IND = sum(p['industria_ul'] or 0 for p in _props_mun)
SIG_IND = sum(1 for p in _props_mun if p.get('industria_sigilo'))
ANO_IND = '2024'

N_REUSO = len(D['pontos_reuso']['features'])
# conta só o que ESTE tema desenha. Incluir o reuso aqui citaria, numa legenda do
# tema Tratamento, cooperativas que só aparecem no tema Reuso.
N_COOP = sum(1 for f in D['pontos']['features']
             if f['properties'].get('tipo') == 'Cooperativa')
# ---------- minimapa: sempre um nível geográfico acima ----------
from minimapa import LARGURA as MINI_W, ALTURA as MINI_H, constroi as constroi_minimapa

MINIS = constroi_minimapa(geojson_ra, geojson_mun)
print(f"minimapa: país + estado ({len(MINIS['estado']['destaques'])} RAs) + "
      f"{len(MINIS['ra'])} recortes de RA")

falha = mat['falha_geocodificacao_ra']
_ord = sorted(falha.items(), key=lambda x: -x[1]['pct'])
pior_ra, pior_d = _ord[0]
melhor_ra, melhor_d = _ord[-1]
n_zeros_falsos = len(mat['municipios_sem_pin'])
total_sem_coord = mat['total_sem_coord']

opcoes_ra = ''.join(f'<option value="{f["properties"]["regiao_administrativa"]}">'
                    f'{f["properties"]["regiao_administrativa"]}</option>'
                    for f in sorted(geojson_ra['features'],
                                    key=lambda f: f['properties']['regiao_administrativa']))

CSS = r'''
*{box-sizing:border-box}
html,body{margin:0;height:100%;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;color:#1a1a1a}
#app{position:absolute;inset:0;display:flex;flex-direction:column}

/* ---------- cabecalho e abas ---------- */
#topo{background:#fff;border-bottom:1px solid #e3e3e3;box-shadow:0 1px 3px rgba(0,0,0,.05);z-index:3;flex-shrink:0}
#topo-linha{display:flex;align-items:center;gap:14px;padding:10px 16px 0}
#marca{font-size:15px;font-weight:700;color:#1B5E20;letter-spacing:-.01em;white-space:nowrap}
#marca span{display:block;font-size:11px;font-weight:400;color:#777;letter-spacing:0}
#abas-wrap{position:relative}
#abas-wrap::after{content:'';position:absolute;right:0;top:0;bottom:0;width:38px;pointer-events:none;
  background:linear-gradient(to right,rgba(255,255,255,0),#fff 72%);opacity:0;transition:opacity .2s}
#abas-wrap.tem-mais::after{opacity:1}
#abas{display:flex;gap:2px;padding:0 10px;overflow-x:auto;scrollbar-width:none;scroll-behavior:smooth}
#abas::-webkit-scrollbar{display:none}
.aba{appearance:none;background:none;border:0;border-bottom:2.5px solid transparent;padding:11px 14px 9px;
  font-size:13px;font-weight:600;color:#6b6b6b;cursor:pointer;white-space:nowrap;transition:color .15s,border-color .15s}
.aba:hover{color:#1B5E20}
.aba.ativa{color:#1B5E20;border-bottom-color:#1B5E20}
.aba-sub{display:block;font-size:10.5px;font-weight:400;color:#999;margin-top:1px}
.aba.ativa .aba-sub{color:#4c8c50}

/* ---------- corpo ---------- */
#corpo{position:relative;flex:1;min-height:0}
#map{position:absolute;inset:0}
#painel{position:absolute;top:14px;left:14px;z-index:2;width:326px;max-height:calc(100% - 28px);
  background:rgba(255,255,255,.975);border-radius:12px;box-shadow:0 4px 22px rgba(0,0,0,.15);
  display:flex;flex-direction:column;overflow:hidden;transition:width .18s ease}
#painel-topo{display:flex;align-items:center;justify-content:space-between;gap:8px;
  padding:13px 15px 9px;border-bottom:1px solid #eee;flex-shrink:0}
#painel-titulo{font-size:13.5px;font-weight:700;color:#1B5E20}
#painel-corpo{overflow-y:auto;padding:12px 15px 15px}
#recolher{appearance:none;background:none;border:1px solid #d5d5d5;border-radius:7px;width:28px;height:28px;
  font-size:13px;line-height:1;color:#1B5E20;cursor:pointer;flex-shrink:0}
#recolher:hover{background:#f2f2f2}
#painel.recolhido{width:auto}
#painel.recolhido #painel-corpo{display:none}
#painel.recolhido #painel-topo{border-bottom:0;padding-bottom:13px}

/* ---------- cartão de abertura (só no nível estado do Hub) ----------
   A primeira tela precisa dizer o que o mapa mostra antes de dizer como ele
   pinta. Os números são grandes porque são lidos de longe, num projetor. */
#abertura{margin:0 0 13px}
.ab-frase{margin:0 0 10px;font-size:14.5px;line-height:1.3;font-weight:700;color:#1B5E20}
.ab-nums{list-style:none;margin:0 0 10px;padding:0;display:flex;flex-direction:column;gap:7px}
.ab-nums li{display:flex;gap:10px;align-items:baseline}
.ab-nums b{flex-shrink:0;min-width:64px;font-size:17px;line-height:1.1;color:#1B5E20;
  font-variant-numeric:tabular-nums}
.ab-nums span{font-size:11.5px;line-height:1.32;color:#555}
.ab-tese{margin:0 0 10px;padding:9px 11px;background:#F1F6EF;border-radius:9px;
  font-size:11.5px;line-height:1.42;color:#444}
.ab-tese b{color:#1B5E20}
.ab-tese a{color:#1B5E20;text-decoration:underline;cursor:pointer}
.ab-dica{margin:0;font-size:11.5px;line-height:1.35;color:#666}

/* ---------- ressalvas recolhidas ----------
   O conteúdo é o mesmo de antes, palavra por palavra. O que muda é que ele
   deixou de ser a caixa mais chamativa da tela de abertura: a ressalva continua
   a um clique, rotulada e com o número honesto visível fechada. */
#qualidade{margin-top:14px}
#qualidade>summary{list-style:none;cursor:pointer;padding:10px 0 0;border-top:1px solid #eee;
  font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:#8a8a8a}
#qualidade>summary::-webkit-details-marker{display:none}
#qualidade>summary::before{content:'▸ ';color:#1B5E20}
#qualidade[open]>summary::before{content:'▾ '}
#qualidade>summary:hover{color:#1B5E20}

/* ---------- procedência: de quando é o dado e onde está o método ---------- */
#procedencia{margin-top:14px;padding-top:10px;border-top:1px solid #eee;
  font-size:10.5px;line-height:1.5;color:#8a8a8a}
#procedencia a{color:#1B5E20}

.secao{font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:#8a8a8a;
  margin:15px 0 7px;padding-top:11px;border-top:1px solid #eee}
.secao:first-child{margin-top:0;padding-top:0;border-top:0}
.leg-item{display:flex;align-items:flex-start;gap:8px;padding:3.5px 1px;font-size:12px;line-height:1.35}
.sw{width:13px;height:13px;border-radius:3.5px;flex-shrink:0;margin-top:1px}
.leg-txt{color:#333}
.leg-sub{display:block;font-size:10.5px;color:#8a8a8a;line-height:1.3}
.sw.hach-liso{background:#8a8a8a}
.sw.hach-leve{background:repeating-linear-gradient(-45deg,#8a8a8a 0 4px,#fff 4px 5.5px)}
.sw.hach-forte{background:repeating-linear-gradient(-45deg,#8a8a8a 0 2px,#fff 2px 3.5px)}

.chk{display:flex;align-items:flex-start;gap:8px;padding:6px 7px;border-radius:7px;font-size:12px;
  cursor:pointer;line-height:1.35;transition:background .12s}
.chk:hover{background:#f4f4f4}
.chk input{margin:1px 0 0;flex-shrink:0;accent-color:#1B5E20;cursor:pointer}
.chk .sw{margin-top:2px}
.chk-txt{flex:1}
.cnt{font-size:11px;color:#888;font-variant-numeric:tabular-nums;flex-shrink:0;margin-top:1px}
.chk input:not(:checked)~.chk-txt,.chk input:not(:checked)~.cnt{opacity:.42}
.chk input:not(:checked)~.sw{opacity:.28}

.sub-bloco{margin-left:8px;padding-left:9px;border-left:2px solid #e4e4e4}
.sub-bloco.off{display:none}
.nota{font-size:10.5px;color:#8a6d3b;background:#FFF8E1;border-radius:6px;padding:8px 10px;
  margin:7px 0 0;line-height:1.42}
.dica{font-size:10.8px;color:#8a8a8a;margin:8px 0 0;line-height:1.4}

#trilha{display:flex;flex-wrap:wrap;gap:4px;align-items:center;font-size:12px;margin-bottom:10px}
#trilha .passo{color:#1B5E20;cursor:pointer;text-decoration:underline;text-underline-offset:2px}
#trilha .passo.atual{color:#333;font-weight:700;text-decoration:none;cursor:default}
#trilha .sep{color:#bbb}
#voltar{display:none;width:100%;margin-bottom:9px;padding:8px 10px;font-size:12.5px;text-align:left;
  border:1px solid #1B5E20;border-radius:7px;background:#E8F5E9;color:#1B5E20;cursor:pointer;font-weight:700}
#voltar:hover{background:#C8E6C9}

.filtro-linha{display:flex;gap:7px;margin-bottom:9px}
select.ctrl{flex:1;min-width:0;font:inherit;font-size:12px;padding:7px 8px;border:1px solid #d5d5d5;
  border-radius:7px;background:#fff;color:#333;cursor:pointer}
.seg{display:flex;border:1px solid #d5d5d5;border-radius:7px;overflow:hidden}
.seg button{appearance:none;background:#fff;border:0;padding:7px 11px;font:inherit;font-size:11.5px;
  color:#666;cursor:pointer;transition:background .12s,color .12s}
.seg button+button{border-left:1px solid #e3e3e3}
.seg button.on{background:#1B5E20;color:#fff;font-weight:600}

.kpis{display:grid;grid-template-columns:1fr 1fr;gap:7px;margin:9px 0 3px}
.kpi{background:#F5F7F5;border-radius:8px;padding:9px 10px}
.kpi b{display:block;font-size:17px;color:#1B5E20;font-variant-numeric:tabular-nums;line-height:1.15}
.kpi span{font-size:10.5px;color:#777;line-height:1.3;display:block;margin-top:1px}
.barra{display:flex;height:9px;border-radius:4px;overflow:hidden;margin:9px 0 5px;background:#eee}
.barra span{display:block}
.vazio{font-size:12px;color:#B00020;background:#FFEBEE;border-radius:7px;padding:9px 11px;
  margin-top:8px;line-height:1.4}

/* ---------- controles do canto superior direito ---------- */
/* Voltar à vista do estado. Existe porque não havia NENHUM caminho de volta
   para quem usa só o dedo: o botão "← Voltar" é exclusivo do Hub e some no
   nível estado, a trilha não é clicável no passo atual, e a aba Contexto não
   tem nem um nem outro. Um gesto de pinça errado deixava o visitante preso num
   recorte sem nome, e o totem assim até o reset por inatividade. */
/* abaixo do minimapa, que começa em 160px e mede __MINI_H__px mais o padding e
   o rótulo — os dois dividiam o mesmo topo e o minimapa, por vir depois no DOM,
   cobria o botão inteiro */
#ver-estado{position:absolute;top:calc(160px + __MINI_H__px + 34px);right:10px;z-index:2;
  background:rgba(255,255,255,.94);border:0;border-radius:6px;
  box-shadow:0 1px 4px rgba(0,0,0,.2);cursor:pointer;
  padding:7px 9px;font:inherit;font-size:10.5px;line-height:1.15;font-weight:700;
  color:#1B5E20;text-align:center;max-width:64px}
#ver-estado:hover{background:#fff}
@media (hover: none){ #ver-estado{padding:11px 10px;font-size:11.5px;max-width:74px} }

#norte{position:absolute;top:112px;right:10px;z-index:2;width:29px;height:40px;
  background:rgba(255,255,255,.94);border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.2);
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:0;
  pointer-events:none;user-select:none}
#norte svg{width:17px;height:17px;display:block}
#norte span{font-size:9.5px;font-weight:700;color:#1B5E20;line-height:1;margin-top:1px}
#minimapa{position:absolute;top:160px;right:10px;z-index:2;
  background:rgba(255,255,255,.94);border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.2);
  padding:4px;pointer-events:none;user-select:none}
#minimapa svg{display:block;width:__MINI_W__px;height:__MINI_H__px}
#mini-rotulo{font-size:9.5px;font-weight:700;color:#5c6b5a;text-align:center;
  padding-top:2px;letter-spacing:.02em}
.maplibregl-ctrl-scale{background:rgba(255,255,255,.88)!important;border-color:#7a7a7a!important;
  border-width:0 1.6px 1.6px!important;color:#333!important;font-size:10.5px!important;
  font-weight:600;padding:1px 5px 2px!important}
@media (max-width:760px){
  #minimapa{display:none}
  #norte{top:106px}
  #ver-estado{top:154px}
}

/* Aviso que só aparece quando o basemap externo foi bloqueado — ver
   basemapAcessivel(). Sem ele o usuário veria um mapa sem rótulo de cidade e
   suporia que está quebrado. */
#aviso-basemap{display:none}
:root.sem-basemap #aviso-basemap{display:block;position:absolute;left:14px;bottom:46px;z-index:2;
  max-width:286px;background:rgba(255,255,255,.95);border:1px solid #e2e2e2;border-radius:7px;
  padding:8px 11px;font-size:11px;color:#555;line-height:1.5;
  box-shadow:0 1px 6px rgba(0,0,0,.09)}
:root.sem-basemap #aviso-basemap b{color:#1B5E20}

/* ---------- pictogramas por tipo de atividade (ver icones.py) ---------- */
.ic{fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;
  stroke-linejoin:round;width:17px;height:17px;display:block}
.sw-ic{width:22px;height:22px;border-radius:6px;flex-shrink:0;display:grid;
  place-items:center;color:#fff;margin-top:-2px}
.sw-ic .ic{width:14px;height:14px;stroke-width:1.9}
.pop-cab{display:flex;gap:9px;align-items:flex-start;margin-bottom:4px}
.pop-ic{width:32px;height:32px;border-radius:9px;flex-shrink:0;display:grid;
  place-items:center;color:#fff}
.pop-ic .ic{width:19px;height:19px}
.pop-cab-txt{min-width:0}

/* ---------- popups ---------- */
.pop-razao{margin:1px 0 0;font-size:11.5px;color:#777;font-style:italic}
.pop-ficha{margin:4px 0 0;font-size:11px;color:#1B5E20;background:#F1F5F1;
  border-radius:4px;padding:3px 6px;display:inline-block}
.maplibregl-popup-content{font-family:inherit;font-size:12.5px;padding:12px 14px;border-radius:9px;
  box-shadow:0 4px 18px rgba(0,0,0,.16)}
.pop-nome{font-weight:700;margin:0 0 2px;font-size:14px;line-height:1.25}
.pop-sub{font-size:11px;color:#888;margin:0 0 5px}
.pop-classe{font-size:12px;margin:0 0 7px;font-weight:700}
.pop-tab{width:100%;border-collapse:collapse;margin-top:2px}
.pop-tab td{padding:2.5px 0;border-bottom:1px solid #eee}
.pop-tab td:last-child{text-align:right;font-variant-numeric:tabular-nums}
.pop-falta{color:#B00020;font-size:11px;margin-top:7px}
.pop-info{font-size:11px;color:#555;margin:0 0 4px}
.pop-info b{color:#1B5E20}
.pop-cob b{color:#B00020}
.pop-det{color:#1B5E20;font-size:11.5px;margin:0 0 3px}
.pop-end{color:#555;font-size:12px;margin:0}
.pop-aprox{color:#b26a00;font-size:10.5px;margin-top:4px}
.pop-dica{font-size:10.8px;color:#8a8a8a;margin:7px 0 0}
.pop-ano{font-size:10.3px;color:#999;font-weight:400;margin:0}
.pop-alerta{font-size:11px;color:#8a6d3b;background:#FFF8E1;border-radius:6px;padding:7px 9px;
  margin:0 0 7px;line-height:1.4}
#bloco-sem-coord{margin-top:9px}
#link-sem-coord{display:inline-block;font-size:11.8px;color:#8a6d3b;font-weight:600;
  text-decoration:underline;text-underline-offset:2px;cursor:pointer}
#link-sem-coord:hover{color:#6d5530}
#corpo-sem-coord{margin-top:7px;max-height:260px;overflow-y:auto;border:1px solid #F0D9A8;
  border-radius:8px;background:#FFFDF7;padding:2px 0}
#ver-mais{width:100%;margin-top:6px;padding:7px;font:inherit;font-size:11.5px;font-weight:600;
  color:#8a6d3b;background:#FFF8E1;border:1px solid #F0D9A8;border-radius:7px;cursor:pointer}
#ver-mais:hover{background:#FFF3D6}
.sc-mun{font-size:10.5px;font-weight:700;color:#8a6d3b;text-transform:uppercase;
  letter-spacing:.03em;padding:8px 11px 3px;position:sticky;top:0;background:#FFFDF7}
.sc-item{padding:5px 11px 6px;border-bottom:1px solid #F5EDDC;font-size:11px;line-height:1.4}
.sc-item:last-child{border-bottom:0}
.sc-nome{font-weight:600;color:#333}
.sc-cnpj{color:#8a8a8a;font-variant-numeric:tabular-nums;font-size:10.5px}
.sc-det{color:#777;font-size:10.5px}
.sc-fora{color:#B00020}
.sw.sw-zerofalso{background:#B00020;position:relative;overflow:hidden}
.sw.sw-zerofalso::after{content:'';position:absolute;inset:0;
  background:radial-gradient(circle at 30% 30%,#fff 1.4px,transparent 1.5px),
             radial-gradient(circle at 75% 75%,#fff 1.4px,transparent 1.5px);
  background-size:9px 9px}

/* ---------- celular: o painel vira gaveta inferior ----------
   Antes o painel era uma folha ancorada no TOPO, com altura quase igual à da
   tela: aberto, cobria o mapa inteiro. Para não cobrir, ele abria recolhido — e
   aí o celular mostrava um mapa colorido sem legenda nenhuma, com a legenda
   escondida atrás de um ☰ que ninguém procura. Era mapa OU legenda, nunca os
   dois.

   Gaveta de meia altura resolve: o mapa fica na metade de cima (e o fitBounds
   sabe disso — ver paddingMapa()), a legenda na de baixo, e um toque no
   cabeçalho alterna meia ↔ cheia. O ✕ continua recolhendo até a barra, para
   quem quiser a tela toda de mapa. */
@media (max-width:760px){
  #topo-linha{padding:8px 12px 0}
  #marca{font-size:13.5px}
  /* A altura é % do #corpo, NUNCA vh. Com vh a gaveta se mede pela janela
     inteira, que inclui os 89 px da barra de abas: a 86vh ela crescia para além
     do topo do #corpo e o próprio cabeçalho — que é o botão de voltar para meia
     altura — sumia atrás do #topo, que é opaco e tem z-index maior. Quem
     expandisse a gaveta ficava sem mapa e sem como voltar, até recarregar.
     Em celular real isso valia até em retrato, porque iOS e Android congelam o
     vh no viewport sem a barra de endereço. */
  /* 52% da área, MAS nunca a ponto de sobrar menos de 190 px de mapa. Em tela
     baixa — celular deitado, 286 px de área útil — a porcentagem sozinha deixava
     103 px, e o fitBounds não conseguia encaixar o estado nessa faixa: o
     MapLibre avisava "Map cannot fit within canvas" e enquadrava errado. */
  #painel{top:auto;bottom:0;left:0;right:0;width:auto;
    height:min(52%, calc(100% - 190px));max-height:none;
    border-radius:15px 15px 0 0;box-shadow:0 -5px 24px rgba(0,0,0,.18);
    transition:height .2s ease}
  #painel.cheio{height:min(88%, calc(100% - 90px))}
  #painel.recolhido{height:auto;width:auto;right:0}
  #painel-topo{position:relative;padding:14px 14px 10px;cursor:pointer}
  /* alça: diz que a gaveta se mexe, sem gastar uma linha de texto */
  #painel-topo::before{content:'';position:absolute;top:6px;left:50%;width:36px;height:4px;
    margin-left:-18px;border-radius:2px;background:#dadada}
  /* alvo de dedo: 28 px erra, e errar aqui faz o oposto do pretendido —
     o toque escapa para a alça e expande em vez de recolher */
  #recolher{width:40px;height:36px;font-size:15px}
  #painel-corpo{padding-bottom:22px}
  .kpis{grid-template-columns:1fr 1fr}

  /* A gaveta encosta no bottom:0 e cobre toda a largura, inclusive recolhida.
     Isso engolia a atribuição do OpenStreetMap/CARTO — que os termos de uso
     exigem visível — e a barra de escala, num mapa cujo assunto é distância.
     Os dois sobem para a faixa de mapa, que existe nos três estados. */
  .maplibregl-ctrl-bottom-left,.maplibregl-ctrl-bottom-right{bottom:auto;top:0}
  /* mesmo motivo: o aviso de basemap bloqueado ficava embaixo da gaveta, logo
     invisível — justamente no cenário de wi-fi de evento que o criou */
  :root.sem-basemap #aviso-basemap{top:10px;bottom:auto;left:10px;right:10px;max-width:none}
}

/* ---------- alvos de dedo ----------
   Vale por tipo de ponteiro, não por largura de tela: um totem de toque pode
   ter 1920 px e nunca entrar na media query do celular, e nele o alvo mínimo é
   o dedo. Só cresce o que se clica — texto e legenda ficam como estão.

   O bloco mora no FIM do CSS, depois das regras-base, e usa `select.ctrl` e não
   `.ctrl`. Media query não acrescenta especificidade: com `.ctrl` (0,1,0) a
   regra perdia para `select.ctrl` (0,1,1) e o seletor de região continuava com
   o alvo de mouse num aparelho de dedo — regra escrita, sem efeito nenhum. */
@media (hover: none){
  .chk{padding:10px 7px}
  .seg button{padding:11px 13px}
  #recolher{width:40px;height:36px}
  select.ctrl{padding:9px 8px}
  #qualidade>summary{padding:14px 0 6px}
  /* os dois alvos que mais importam num totem: fechar a ficha e desfazer um
     zoom acidental. O X do MapLibre é só o glifo (20x18) e os botões de zoom
     têm 29 px — pequenos demais para o dedo, e o zoom é a única volta de um
     gesto de pinça sem querer. */
  .maplibregl-popup-close-button{width:40px;height:40px;font-size:21px;line-height:1;
    display:grid;place-items:center}
  .maplibregl-ctrl-group button{width:42px;height:42px}
  #trilha .passo{display:inline-block;padding:9px 4px}
}
'''

JS = r'''
const geojsonRA = __RA__;
const geojsonMun = __MUN__;
/* Os pontos chegam em COLUNAS, não como uma FeatureCollection — ver
   compacta_pontos.py para o porquê e para o formato. Esta função reconstrói a
   coleção idêntica, então todo o resto do app continua lendo
   `geojsonPontos.features[i].properties.x` como sempre leu.
   `null` numa coluna significa que aquele ponto NÃO TEM o campo, o que é
   diferente de tê-lo vazio. */
function expandePontos(c) {
  const chaves = Object.keys(c.col);
  const feats = new Array(c.n);
  for (let i = 0; i < c.n; i++) {
    const p = {};
    for (const k of chaves) {
      const col = c.col[k];
      const v = col.dic ? col.dic[col.i[i]] : col.v[i];
      if (v !== null) p[k] = v;
    }
    feats[i] = {type: 'Feature',
                geometry: {type: 'Point', coordinates: [c.lon[i], c.lat[i]]},
                properties: p};
  }
  return {type: 'FeatureCollection', features: feats};
}
const geojsonPontos = expandePontos(__PONTOS__);
const geojsonCoops = __COOPS__;
const matchClasse = __MATCH_CLASSE__;
const matchEstagio = __MATCH_ESTAGIO__;
const matchCamada = __MATCH_CAMADA__;
const matchMaterial = __MATCH_MATERIAL__;
const matchCiclo = __MATCH_CICLO__;
const matchCircular = __MATCH_CIRCULAR__;
const matchReuso = __MATCH_REUSO__;
const matchTipo = __MATCH_TIPO__;
const matchPorte = __MATCH_PORTE__;
const N_CAMADAS = __N_CAMADAS__;
/* Os pontos de reuso não carregam `detalhe` — ver dados_app.py. O popup o
   reconstrói daqui, que são 28 entradas contra 60 mil repetições no arquivo. */
const CNAE_DESC = __CNAE_DESC__;
const COR_TIPO = __COR_TIPO__;
/* O tema Reuso baixa seus 60 mil pontos na primeira abertura. Começa vazio. */
let geojsonReuso = {type: 'FeatureCollection', features: []};
let reusoCarregado = false, reusoCarregando = false;
const semCoordenada = __SEM_COORD__;
const RESUMO_QUALIDADE = __RESUMO_QUALIDADE_JS__;
const PALETA = __PALETA__;
const ESTAGIOS = __ESTAGIOS__;
const ESTAGIO_NOMES = __ESTAGIO_NOMES__;
const TEM_CONTEXTO = __TEM_CONTEXTO__;

/* ---------- escolha do basemap ----------
   O basemap do CARTO vem de basemaps.cartocdn.com. Em ambiente com CSP
   restritiva — o Artifact do claude.ai é um — toda requisição a outro domínio é
   bloqueada SEM ERRO VISÍVEL, e aí o MapLibre nunca dispara 'load': o mapa
   inteiro fica em branco, sem nada na tela que explique o motivo.

   Por isso o estilo é testado ANTES de o mapa existir. Se responder, usa-se o
   CARTO. Se não, um estilo mínimo embutido: os polígonos de município e de
   Região Administrativa já vêm nesta página, então a geografia continua toda
   lá — o que se perde são os rótulos de cidade e o entorno do estado, não o
   mapa. O aviso no rodapé diz isso a quem estiver vendo.

   A requisição é síncrona de propósito: o estilo precisa estar decidido na
   linha seguinte, e quando está bloqueada ela falha na hora, sem espera. */
const ESTILO_CARTO = 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json';
const ESTILO_LOCAL = {
  version: 8, sources: {},
  layers: [{id: 'fundo', type: 'background',
            paint: {'background-color': '#EDEFEE'}}],
};
function basemapAcessivel() {
  try {
    const x = new XMLHttpRequest();
    x.open('GET', ESTILO_CARTO, false);
    x.send();
    return x.status >= 200 && x.status < 300;
  } catch (e) {
    return false;
  }
}
const COM_BASEMAP = basemapAcessivel();
if (!COM_BASEMAP) document.documentElement.classList.add('sem-basemap');

const map = new maplibregl.Map({
  container: 'map',
  style: COM_BASEMAP ? ESTILO_CARTO : ESTILO_LOCAL,
  center: [-48.6, -22.3], zoom: 6,
});
map.addControl(new maplibregl.NavigationControl({showCompass: false}), 'top-right');
map.addControl(new maplibregl.ScaleControl({maxWidth: 110, unit: 'metric'}), 'bottom-left');

// Minimapa: sempre um nível geográfico ACIMA do que está na tela.
//   estado    -> país, com SP destacado
//   região    -> estado, com a RA destacada
//   município -> a RA, com o município destacado
const MINIS = __MINIS__;
const MINI_W = __MINI_W__, MINI_H = __MINI_H__;
let miniAtual = null;

function recorteMinimapa() {
  if (tema !== 'hub') {
    // os outros temas são visões estaduais: o contexto útil é o país
    return {dados: MINIS.pais, destaque: MINIS.pais.destaque, rotulo: MINIS.pais.rotulo};
  }
  if (nivel === 'municipio' && raSel && MINIS.ra[raSel]) {
    const r = MINIS.ra[raSel];
    return {dados: r, destaque: r.destaques[munSel] || '', rotulo: r.rotulo};
  }
  if (nivel === 'regiao' && raSel) {
    return {dados: MINIS.estado, destaque: MINIS.estado.destaques[raSel] || '',
            rotulo: MINIS.estado.rotulo};
  }
  return {dados: MINIS.pais, destaque: MINIS.pais.destaque, rotulo: MINIS.pais.rotulo};
}

function projMini(proj, lon, lat) {
  return [(lon - proj.lon0) * proj.klon * proj.esc + proj.dx,
          (proj.lat1 - lat) * proj.esc + proj.dy];
}

function atualizarMinimapa() {
  const r = $('#mini-vista');
  if (!r) return;
  const rec = recorteMinimapa();
  if (rec !== miniAtual) {
    $('#mini-fundo').setAttribute('d', rec.dados.fundo);
    $('#mini-destaque').setAttribute('d', rec.destaque);
    $('#mini-rotulo').textContent = rec.rotulo;
    miniAtual = rec;
  }
  const proj = rec.dados.proj;
  const b = map.getBounds();
  const [x1, y1] = projMini(proj, b.getWest(), b.getNorth());
  const [x2, y2] = projMini(proj, b.getEast(), b.getSouth());
  // recorta ao quadro: em zoom baixo a vista é maior que o recorte mostrado
  const ax = Math.max(0, Math.min(x1, x2)), ay = Math.max(0, Math.min(y1, y2));
  const bx = Math.min(MINI_W, Math.max(x1, x2)), by = Math.min(MINI_H, Math.max(y1, y2));
  r.setAttribute('x', ax); r.setAttribute('y', ay);
  r.setAttribute('width', Math.max(0, bx - ax));
  r.setAttribute('height', Math.max(0, by - ay));
}
map.on('move', atualizarMinimapa);

/* ================= estado ================= */
let tema = 'hub';
let nivel = 'estado';          // hub: estado | regiao | municipio
let raSel = null, munSel = null, munNome = null;
// Cada nível tem a escala que faz sentido nele, e o padrão segue a navegação:
//   estado  -> MÉDIA municipal das RAs. A escada composicional, agregada por região,
//              volta a esconder o vazio interno: uma RA inteira é "Circular" tendo um
//              único estabelecimento de tratamento e um quarto dos municípios zerados.
//              O caso concreto, com o número do dia, está no #aviso-escada — que é
//              interpolado justamente para não envelhecer como este comentário fez.
//   município -> ESCADA composicional (básico/estruturado/circular). Aqui não há
//              agregação, então presença é a realidade local — e o nome comunica
//              melhor que "2 de 4", além de separar os 209 "incipientes" que a
//              contagem misturava com quem tem coleta + reciclagem de fato.
// O botão continua trocando a escala para comparar; ao mudar de nível ela volta ao padrão.
const ESCALA_PADRAO = {estado: 'classe', regiao: 'estagio', municipio: 'estagio'};
let corHub = ESCALA_PADRAO.estado;   // classe | estagio
let modo = 'pontos';           // pontos | calor  (temas tratamento/biologico)
let corTrat = 'camada';        // camada | circular  (tema tratamento)
let filtroRA = '';             // filtro global de RA nos temas de pontos

const $ = (s) => document.querySelector(s);
const num = (v, c = 1) => Number(v).toFixed(c).replace('.', ',');
const inteiro = (v) => Number(v).toLocaleString('pt-BR');
const lista = (d) => (typeof d === 'string' ? JSON.parse(d) : d);

/* ================= utilidades de mapa ================= */
function limites(feat) {
  const b = new maplibregl.LngLatBounds();
  (function anda(c) {
    if (typeof c[0] === 'number') { b.extend(c); return; }
    c.forEach(anda);
  })(feat.geometry.coordinates);
  return b;
}
function limitesDe(feats) {
  const b = new maplibregl.LngLatBounds();
  feats.forEach(f => b.extend(limites(f)));
  return b;
}
const ehCelular = () => window.matchMedia('(max-width: 760px)').matches;

/* O painel é um overlay: o mapa não sabe que ele existe, e o fitBounds centrava
   o estado na janela INTEIRA — a faixa oeste (Presidente Prudente, parte de
   Araçatuba) ficava atrás do painel, justamente a parte que o discurso chama de
   deserto. O padding devolve ao enquadramento o espaço que sobra de verdade:
   à direita do painel no computador, acima da gaveta no celular.

   Os Math.min são trava, não estética: padding maior que o lado disponível faz
   o MapLibre calcular escala negativa. A trava mede o CONTÊINER DO MAPA, não a
   janela — o mapa vive dentro do #corpo, que é menor que a janela, e travar
   pela janela deixava passar valores grandes demais em telas baixas.

   Recolhida, a gaveta ainda ocupa a barra de título: esses pixels entram no
   padding, senão a borda sul do estado fica atrás dela. */
function paddingMapa() {
  const p = document.getElementById('painel');
  const c = map.getContainer();
  let pad = {top: 30, bottom: 30, left: 30, right: 30};
  if (p) {
    const recolhido = p.classList.contains('recolhido');
    if (ehCelular()) {
      pad = {...pad, top: 20, left: 16, right: 16,
             bottom: p.offsetHeight + (recolhido ? 6 : 14)};
    } else if (!recolhido) {
      pad = {...pad, left: p.offsetWidth + 28};
    }
  }
  // Rede de segurança: o padding nunca pode engolir o canvas. Isso acontece no
  // carregamento, antes de o layout assentar — o mapa ainda tem tamanho zero ou
  // parcial e o painel já tem altura —, e aí o MapLibre descarta o
  // enquadramento com "Map cannot fit within canvas". Quando a sobra fica abaixo
  // do mínimo, os dois lados encolhem na mesma proporção, preservando a
  // assimetria que existe para desviar do painel.
  const MIN = 120;
  const encolhe = (a, b, total) => {
    if (total <= 0) return [0, 0];
    if (total - a - b >= MIN) return [a, b];
    const f = Math.max(0, (total - MIN) / (a + b || 1));
    return [Math.floor(a * f), Math.floor(b * f)];
  };
  [pad.left, pad.right] = encolhe(pad.left, pad.right, c.clientWidth);
  [pad.top, pad.bottom] = encolhe(pad.top, pad.bottom, c.clientHeight);
  return pad;
}

function enquadrarEstado(anim) {
  map.resize();
  // Enquadrar num container que ainda não tem tamanho não posiciona nada e faz
  // o MapLibre descartar a câmera com "Map cannot fit within canvas". Acontece
  // nos primeiros instantes do carregamento; o ResizeObserver lá embaixo chama
  // esta função de novo assim que o container ganha tamanho de verdade.
  const c = map.getContainer();
  if (c.clientWidth < 120 || c.clientHeight < 120) return;
  map.fitBounds(limitesDe(geojsonRA.features),
                {padding: paddingMapa(), maxZoom: 9, duration: anim ? 600 : 0});
}
const vis = (id, v) => { if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', v ? 'visible' : 'none'); };

/* ================= hachura ================= */
function registraPontilhado(nome, tile, raio, alpha) {
  const c = document.createElement('canvas');
  c.width = c.height = tile;
  const x = c.getContext('2d');
  x.clearRect(0, 0, tile, tile);
  x.fillStyle = `rgba(255,255,255,${alpha})`;
  // dois pontos por ladrilho, deslocados, para o padrão não formar linhas
  [[tile * 0.25, tile * 0.25], [tile * 0.75, tile * 0.75]].forEach(([px, py]) => {
    x.beginPath(); x.arc(px, py, raio, 0, Math.PI * 2); x.fill();
  });
  map.addImage(nome, x.getImageData(0, 0, tile, tile), {pixelRatio: 2});
}

function registraHachura(nome, tile, largura, alpha, passos) {
  const c = document.createElement('canvas');
  c.width = c.height = tile;
  const x = c.getContext('2d');
  x.clearRect(0, 0, tile, tile);
  x.strokeStyle = `rgba(255,255,255,${alpha})`;
  x.lineWidth = largura;
  const passo = (2 * tile) / passos;
  for (let k = 0; k <= 2 * tile; k += passo) {
    x.beginPath(); x.moveTo(k - tile - 1, tile + 1); x.lineTo(k + 1, -1); x.stroke();
  }
  map.addImage(nome, x.getImageData(0, 0, tile, tile), {pixelRatio: 2});
}

/* ================= popups ================= */
/* closeButton ligado: no computador esta ficha some sozinha quando o ponteiro
   sai, mas no toque não há "sair" — sem o X ela ficava na tela até o visitante
   tocar outro município, cobrindo justamente a área que ele quer ver.
   closeOnClick continua desligado de propósito: no Hub o segundo toque é o que
   abre a região, e fechar no clique engoliria esse gesto. */
const popRegiao = new maplibregl.Popup({closeButton: true, closeOnClick: false, maxWidth: '310px'});
const popPonto = new maplibregl.Popup({closeButton: true, closeOnClick: true, maxWidth: '290px'});

function barraEstagio(dist, n) {
  const fat = dist.map((c, i) => c
    ? `<span style="width:${(100 * c / n).toFixed(2)}%;background:${PALETA[i]}" title="${c} município(s): ${ESTAGIO_NOMES[i]}"></span>`
    : '').join('');
  return `<div class="barra">${fat}</div>`;
}

function htmlRegiao(p, tipo) {
  const ehMun = tipo === 'municipio';
  const titulo = ehMun ? p.nome : p.regiao_administrativa;
  const sub = ehMun
    ? `<p class="pop-sub">${p.regiao_administrativa}</p>`
    : `<p class="pop-sub">${p.n_mun} municípios · média ${num(p.media, 2)} de 4 serviços</p>`;
  // o município mostra SEMPRE as duas leituras: o estágio nomeia a composição da
  // cadeia, a contagem dá a granularidade. São complementares, não alternativas.
  const iEst = ESTAGIOS.indexOf(p.estagio);
  let cabeca;
  if (ehMun) {
    cabeca = `<p class="pop-classe" style="color:${PALETA[iEst]}">${ESTAGIO_NOMES[iEst]}`
      + `<span class="pop-ano"> · ${p.classe} de 4 serviços</span></p>`;
  } else if (corHub === 'estagio') {
    cabeca = `<p class="pop-classe" style="color:${PALETA[iEst]}">${ESTAGIO_NOMES[iEst]}`
      + `<span class="pop-ano"> · presença em algum ponto da região</span></p>`;
  } else {
    cabeca = `<p class="pop-classe" style="color:${PALETA[p.classe]}">`
      + `Classe ${p.classe} — ${p.classe_desc}</p>`;
  }
  const zf = (ehMun && (p.sem_pin === true || p.sem_pin === 'true'))
    ? `<p class="pop-alerta">As <b>${p.nao_geocodificadas}</b> empresa(s) deste município
       contam no índice, mas <b>não aparecem como ponto</b> — o endereço delas não foi
       localizado. Abrir o município não mostrará pinos.</p>` : '';
  const ctx = (TEM_CONTEXTO && ehMun && (p.populacao || p.idhm)) ? `
    <p class="pop-info">${p.populacao ? inteiro(p.populacao) + ' habitantes' : ''}${p.populacao && p.idhm ? ' · ' : ''}${p.idhm ? 'IDHM ' + num(p.idhm, 3) : ''}</p>` : '';
  const bloco = ehMun ? '' : `
    ${barraEstagio(lista(p.dist_estagio), p.n_mun)}
    <p class="pop-info pop-cob"><b>${p.n_vazios} de ${p.n_mun} municípios (${num(p.pct_vazio)}%)</b> sem nenhum registro</p>
    <p class="pop-info">Serviços presentes em algum ponto da região: <b>${p.servicos_presentes} de 4</b></p>`;
  return `
    <p class="pop-nome">${titulo}</p>${sub}${cabeca}${zf}${ctx}${bloco}
    <table class="pop-tab">
      <tr><td>Coleta</td><td>${inteiro(p.coleta)}</td></tr>
      <tr><td>Reciclagem</td><td>${inteiro(p.reciclagem)}</td></tr>
      <tr><td>Tratamento/Disposição</td><td>${inteiro(p.tratamento)}</td></tr>
      <tr><td>Orgânicos (compost. + energia)</td><td>${inteiro(p.organicos)}</td></tr>
      <tr><td><b>Total de iniciativas</b></td><td><b>${inteiro(p.total_iniciativas)}</b></td></tr>
    </table>
    ${p.faltando !== 'nenhum elemento' ? `<p class="pop-falta">Nenhum registro em toda a área: ${p.faltando}</p>` : ''}`;
}

/* Qual pictograma representa este ponto. A ordem importa: um ponto de reuso tem
   grupo próprio; uma usina de energia é lida pelo ciclo (biogás ou biomassa),
   não pela camada genérica 'organicos' com que entra na cadeia de resíduo; o
   resto é a camada da cadeia. */
function tipoDoPonto(p) {
  if (p.reuso) return p.reuso;
  if (p.setor === 'energia') return p.ciclo || '';
  return p.camada || '';
}

function cabecalhoPonto(p) {
  const t = tipoDoPonto(p);
  const cor = COR_TIPO[t];
  const disco = cor
    ? `<span class="pop-ic" style="background:${cor}">`
      + `<svg class="ic" aria-hidden="true"><use href="#ic-${t}"/></svg></span>`
    : '';
  return `<div class="pop-cab">${disco}<div class="pop-cab-txt">`
    + `<p class="pop-nome">${p.nome}</p>`
    + (p.razao ? `<p class="pop-razao">${p.razao}</p>` : '')
    + `</div></div>`;
}

function htmlPonto(p) {
  if (p.setor === 'energia') {
    return cabecalhoPonto(p)
      + `<p class="pop-det">${p.detalhe} · ${num(p.mw, 1)} MW</p>`
      + `<p class="pop-end">${p.municipio}</p>`
      + (p.proprietario ? `<p class="pop-end">${p.proprietario}</p>` : '');
  }
  // razão social, tipo e porte vêm do cadastro de EMPRESAS da Receita (item 5 do
  // escopo). A razão social é o que resolve o popup: nome fantasia está vazio em
  // 79% dos estabelecimentos e esses pontos abriam sem identificação nenhuma.
  // `tipo` só é exibido quando não é 'Privada' — são 99,5% dos pontos, e repetir
  // "Privada" em quinze mil popups não informa nada.
  const ficha = [
    p.tipo && p.tipo !== 'Privada' ? `<b>${p.tipo}</b>` : '',
    p.porte && p.porte !== 'Não informado' ? p.porte : '',
  ].filter(Boolean).join(' · ');
  const det = p.detalhe || CNAE_DESC[p.cnae] || '';
  return cabecalhoPonto(p)
    + (det ? `<p class="pop-det">${det}</p>` : '')
    + (ficha ? `<p class="pop-ficha">${ficha}</p>` : '')
    + `<p class="pop-end">${p.endereco}</p>`
    // Três níveis de precisão, não dois. Ver precisao() em dados_app.py: dizer
    // "centro do CEP" para um ponto que está no centro do MUNICÍPIO prometia uma
    // precisão que o dado não tem, e era o que este mapa fazia até 26/11/2026.
    + (p.aprox === 'rua'
         ? '<p class="pop-aprox">No logradouro, sem o número</p>'
       : p.aprox === 'area'
         ? '<p class="pop-aprox">Localização aproximada — endereço não encontrado,'
           + ' o ponto cai no centro da área do CEP</p>'
       : p.aprox === 'cep'
         ? '<p class="pop-aprox">Localização aproximada — endereço não encontrado,'
           + ' o ponto cai no centro do município</p>'
       : '');
}

/* ================= filtros dos temas de pontos ================= */
function camadasLigadas() {
  return [...document.querySelectorAll('[data-camada]')].filter(c => c.checked).map(c => c.dataset.camada);
}
function materiaisLigados() {
  return [...document.querySelectorAll('[data-material]')].filter(c => c.checked).map(c => c.dataset.material);
}
function ciclosLigados() {
  return [...document.querySelectorAll('[data-ciclo]')].filter(c => c.checked).map(c => c.dataset.ciclo);
}

function filtroTratamento() {
  const cams = camadasLigadas();
  const mats = materiaisLigados();
  // triagem tem sub-camada: quando ligada, o ponto precisa passar TAMBÉM pelo material
  const semTriagem = cams.filter(c => c !== 'triagem');
  const cond = ['any',
    ['in', ['get', 'camada'], ['literal', semTriagem]],
    ['all', ['==', ['get', 'camada'], 'triagem'],
            ['in', ['get', 'material'], ['literal', cams.includes('triagem') ? mats : []]]]];
  return filtroRA ? ['all', cond, ['==', ['get', 'ra'], filtroRA]] : cond;
}
function filtroCiclo() {
  const cond = ['in', ['get', 'ciclo'], ['literal', ciclosLigados()]];
  return filtroRA ? ['all', cond, ['==', ['get', 'ra'], filtroRA]] : cond;
}
function reusosLigados() {
  return [...document.querySelectorAll('[data-reuso]')].filter(c => c.checked).map(c => c.dataset.reuso);
}
function filtroReuso() {
  const cond = ['in', ['get', 'reuso'], ['literal', reusosLigados()]];
  return filtroRA ? ['all', cond, ['==', ['get', 'ra'], filtroRA]] : cond;
}

function aplicarFiltros() {
  if (!map.getLayer('pontos-tema')) return;
  const f = tema === 'tratamento' ? filtroTratamento()
          : tema === 'biologico' ? filtroCiclo()
          : ['==', ['get', 'setor'], '__nada__'];
  map.setFilter('pontos-tema', f);
  map.setFilter('calor-tema', f);
  // o reuso tem fonte própria, então filtra separado — e nunca é filtrado pelas
  // camadas do tema Tratamento, que não se aplicam a ele
  if (map.getLayer('pontos-reuso')) {
    const fr = tema === 'reuso' ? filtroReuso() : ['==', ['get', 'setor'], '__nada__'];
    map.setFilter('pontos-reuso', fr);
    map.setFilter('calor-reuso', fr);
  }
  sincronizaPictogramas();
  atualizarContagem();
}

function atualizarContagem() {
  const alvo = tema === 'biologico' ? $('#contagem-bio')
             : tema === 'reuso' ? $('#contagem-reuso') : $('#contagem');
  if (!alvo) return;

  // o reuso conta sobre a sua própria coleção, que pode ainda estar vazia
  if (tema === 'reuso') {
    const grupos = reusosLigados();
    let n = 0, muns = new Set();
    for (const f of geojsonReuso.features) {
      const p = f.properties;
      if (filtroRA && p.ra !== filtroRA) continue;
      if (!grupos.includes(p.reuso)) continue;
      n++; muns.add(p.municipio);
    }
    alvo.innerHTML =
      `<div class="kpi"><b>${inteiro(n)}</b><span>estabelecimentos visíveis</span></div>`
      + `<div class="kpi"><b>${inteiro(muns.size)}</b><span>municípios alcançados</span></div>`;
    return;
  }

  let n = 0, mw = 0;
  const cams = camadasLigadas(), mats = materiaisLigados(), cics = ciclosLigados();
  for (const f of geojsonPontos.features) {
    const p = f.properties;
    if (filtroRA && p.ra !== filtroRA) continue;
    let ok = false;
    if (tema === 'tratamento') {
      ok = p.camada === 'triagem'
        ? (cams.includes('triagem') && mats.includes(p.material))
        : cams.includes(p.camada);
    } else if (tema === 'biologico') {
      ok = cics.includes(p.ciclo);
    }
    if (ok) { n++; mw += p.mw || 0; }
  }
  alvo.innerHTML = tema === 'biologico'
    ? `<div class="kpi"><b>${inteiro(n)}</b><span>unidades visíveis</span></div>`
      + `<div class="kpi"><b>${num(mw, 1)}</b><span>MW de potência</span></div>`
    : `<div class="kpi"><b>${inteiro(n)}</b><span>estabelecimentos visíveis</span></div>`
      + `<div class="kpi"><b>${cams.length}</b><span>de ${N_CAMADAS} camadas ativas</span></div>`;
}

/* ================= hub: navegação ================= */
function pintarHub() {
  const expr = corHub === 'estagio' ? matchEstagio : matchClasse;
  if (map.getLayer('ra-fill')) map.setPaintProperty('ra-fill', 'fill-color', expr);
  if (map.getLayer('mun-fill')) map.setPaintProperty('mun-fill', 'fill-color', expr);
  $('#leg-classe').style.display = (corHub === 'classe' && nivel === 'estado') ? '' : 'none';
  $('#leg-nivel').style.display = (corHub === 'classe' && nivel !== 'estado') ? '' : 'none';
  $('#leg-estagio').style.display = corHub === 'estagio' ? '' : 'none';
  $('#leg-hachura').style.display = corHub === 'classe' ? '' : 'none';
  $('#titulo-escala').textContent = corHub === 'estagio'
    ? (nivel === 'estado' ? 'Estágio da cadeia na região' : 'Estágio da cadeia no município')
    : (nivel === 'estado' ? 'Maturidade da região (média)' : 'Serviços no município');
  // aviso quando o usuário força a escada no estado — é a leitura que esconde o vazio
  $('#aviso-escada').style.display =
    (corHub === 'estagio' && nivel === 'estado') ? '' : 'none';
  // a frase do cartão explica a cor, então tem de mudar junto com ela: dizer
  // "é a média" enquanto o mapa está pintado pela escada descreve outra tela
  const cor = $('#ab-cor');
  if (cor) {
    cor.innerHTML = corHub === 'estagio'
      ? 'A cor mostra <b>quais elos da cadeia existem</b> em algum ponto da região — '
        + 'presença, não quantidade.'
      : 'A cor de cada região é a <b>média</b> dos municípios dela.';
  }
}

const OP_CHEIA = 0.75, OP_FRACA = 0.28;

function visibilidadeHub() {
  const est = nivel === 'estado', reg = nivel === 'regiao', mun = nivel === 'municipio';
  vis('ra-fill', est); vis('ra-hachura', est && corHub === 'classe'); vis('ra-linha', est);
  vis('mun-fill', reg || mun); vis('mun-hachura', (reg || mun) && corHub === 'classe'); vis('mun-linha', reg || mun);
  vis('mun-zerofalso', reg || mun);
  vis('pontos-hub', mun);
  sincronizaPictogramas();
  if (map.getLayer('mun-fill')) {
    map.setPaintProperty('mun-fill', 'fill-opacity', mun ? OP_FRACA : OP_CHEIA);
    map.setFilter('mun-fill', mun ? ['==', ['get', 'municipio_norm'], munSel]
                                  : ['==', ['get', 'regiao_administrativa'], raSel || '']);
  }
  if (map.getLayer('mun-hachura')) {
    map.setPaintProperty('mun-hachura', 'fill-opacity', mun ? 0.3 : 0.85);
    map.setFilter('mun-hachura', ['all', ['!=', ['get', 'listras'], 'liso'],
      mun ? ['==', ['get', 'municipio_norm'], munSel]
          : ['==', ['get', 'regiao_administrativa'], raSel || '']]);
  }
  if (map.getLayer('mun-zerofalso')) {
    map.setPaintProperty('mun-zerofalso', 'fill-opacity', mun ? 0.35 : 0.9);
    map.setFilter('mun-zerofalso', ['all', ['==', ['get', 'sem_pin'], true],
      mun ? ['==', ['get', 'municipio_norm'], munSel]
          : ['==', ['get', 'regiao_administrativa'], raSel || '']]);
  }
  if (map.getLayer('mun-linha')) {
    map.setPaintProperty('mun-linha', 'line-opacity', mun ? 0.5 : 1);
    map.setFilter('mun-linha', mun ? ['==', ['get', 'municipio_norm'], munSel]
                                   : ['==', ['get', 'regiao_administrativa'], raSel || '']);
  }
  if (map.getLayer('pontos-hub')) {
    map.setFilter('pontos-hub', ['==', ['get', 'municipio_norm'], munSel || '__nada__']);
    sincronizaPictogramas();
  }
  $('#leg-pins').style.display = mun ? '' : 'none';
  // O cartão de abertura fala do estado inteiro. Ao descer para uma região ele
  // deixa de ser a leitura da tela e vira ruído, então sai.
  const ab = $('#abertura');
  if (ab) ab.style.display = est ? '' : 'none';
  atualizarSemCoord();
  atualizarMinimapa();
  pintarHub();
  trilha();
}

// Lista as empresas que existem na base mas não entraram no mapa. Aparece no nível
// região (todas as da RA) e no nível município (só as dele): no estado a lista inteira
// não ajudaria ninguém, e o número varia a cada atualização da base.
const PAGINA_SEM_COORD = 10;
let listaSemCoord = [];      // as empresas do recorte atual
let mostradosSemCoord = 0;   // quantas já foram renderizadas

function itemSemCoordHTML(e, comMunicipio) {
  return `
    <div class="sc-item">
      <div class="sc-nome">${e.nome || '<span class="sc-det">(sem nome fantasia)</span>'}</div>
      <div class="sc-cnpj">${e.cnpj}</div>
      <div class="sc-det">${e.atividade}</div>
      <div class="sc-det">${e.endereco}${comMunicipio ? ' · ' + e.municipio : ''}</div>
      ${e.motivo === 'fora'
        ? '<div class="sc-det sc-fora">coordenada caiu fora de SP — descartada</div>' : ''}
    </div>`;
}

function renderizarMaisSemCoord() {
  const corpo = $('#corpo-sem-coord');
  const fatia = listaSemCoord.slice(mostradosSemCoord, mostradosSemCoord + PAGINA_SEM_COORD);
  // no nível município o nome dele já está na trilha, então não repete em cada item
  corpo.insertAdjacentHTML('beforeend',
    fatia.map(e => itemSemCoordHTML(e, nivel !== 'municipio')).join(''));
  mostradosSemCoord += fatia.length;

  const restam = listaSemCoord.length - mostradosSemCoord;
  const btn = $('#ver-mais');
  btn.style.display = restam > 0 ? '' : 'none';
  if (restam > 0) {
    btn.textContent = `Ver mais ${Math.min(restam, PAGINA_SEM_COORD)} (faltam ${restam})`;
  }
}

// Lista as empresas que existem na base mas não entraram no mapa. Aparece no nível
// região (todas as da RA) e no nível município (só as dele): no estado a lista inteira
// não ajudaria ninguém, e o número varia a cada atualização da base. Começa fechada: é uma ressalva, não o conteúdo principal.
/* O título do bloco de ressalvas é estadual e fixo. Com a lista de empresas sem
   coordenada agora DENTRO dele, quem abre uma região não tem como saber que
   aquele recorte tem estabelecimentos fora do mapa — a informação existe, mas
   atrás de um resumo que fala de outra coisa. Então o título passa a contar o
   recorte, e o bloco abre sozinho quando há o que declarar. */
let qualidadeAbertoPeloApp = false;
function tituloQualidade(txt, abrir) {
  const d = $('#qualidade');
  if (!d) return;
  d.querySelector('summary').textContent = txt;
  if (abrir) { d.open = true; qualidadeAbertoPeloApp = true; }
  // fecha só o que o app abriu: se foi a pessoa que abriu para ler o método,
  // fechar na volta ao estado seria tirar da mão dela o que ela pediu
  else if (qualidadeAbertoPeloApp) { d.open = false; qualidadeAbertoPeloApp = false; }
}

function atualizarSemCoord() {
  const bloco = $('#bloco-sem-coord');
  const semRessalva = () => {
    bloco.style.display = 'none';
    tituloQualidade(RESUMO_QUALIDADE, false);
  };
  if (nivel === 'estado') { semRessalva(); return; }
  listaSemCoord = nivel === 'municipio'
    ? semCoordenada.filter(e => e.municipio_norm === munSel)
    : semCoordenada.filter(e => e.ra === raSel);
  if (!listaSemCoord.length) { semRessalva(); return; }

  bloco.style.display = '';
  tituloQualidade(
    `Qualidade da localização — ${inteiro(listaSemCoord.length)} fora do mapa neste recorte`,
    true);
  const n = listaSemCoord.length;
  $('#link-sem-coord').textContent =
    `${inteiro(n)} ${n === 1 ? 'empresa sem geolocalização definida' : 'empresas sem geolocalização definida'}`;
  // volta ao estado fechado a cada troca de recorte
  $('#corpo-sem-coord').style.display = 'none';
  $('#corpo-sem-coord').innerHTML = '';
  $('#ver-mais').style.display = 'none';
  mostradosSemCoord = 0;
}

function trilha() {
  const btn = $('#voltar');
  btn.style.display = nivel === 'estado' ? 'none' : 'block';
  btn.textContent = nivel === 'municipio' ? `← Voltar para ${raSel}` : '← Voltar para o estado';
  let h = nivel === 'estado'
    ? '<span class="passo atual">Estado de SP</span>'
    : '<span class="passo" data-ir="estado">Estado de SP</span>';
  if (raSel) {
    h += ' <span class="sep">›</span> ' + (nivel === 'regiao'
      ? `<span class="passo atual">${raSel}</span>`
      : `<span class="passo" data-ir="regiao">${raSel}</span>`);
  }
  if (munNome) h += ` <span class="sep">›</span> <span class="passo atual">${munNome}</span>`;
  const el = $('#trilha');
  el.innerHTML = h;
  el.querySelectorAll('.passo[data-ir]').forEach(p => p.addEventListener('click', () => {
    p.dataset.ir === 'estado' ? irEstado() : irRegiao(raSel);
  }));
}

function escalaDoNivel() {
  corHub = ESCALA_PADRAO[nivel];
  document.querySelectorAll('[data-corhub]').forEach(b =>
    b.classList.toggle('on', b.dataset.corhub === corHub));
}

function irEstado() {
  nivel = 'estado'; raSel = null; munSel = null; munNome = null;
  escalaDoNivel();
  $('#hub-vazio').style.display = 'none';
  visibilidadeHub();
  enquadrarEstado(true);
}
function irRegiao(ra) {
  nivel = 'regiao'; raSel = ra; munSel = null; munNome = null;
  escalaDoNivel();
  $('#hub-vazio').style.display = 'none';
  visibilidadeHub();
  const fs = geojsonMun.features.filter(f => f.properties.regiao_administrativa === ra);
  if (fs.length) map.fitBounds(limitesDe(fs), {padding: paddingMapa(), maxZoom: 11, duration: 600});
}
function irMunicipio(norm, nome) {
  nivel = 'municipio'; munSel = norm; munNome = nome;
  escalaDoNivel();
  visibilidadeHub();
  const f = geojsonMun.features.find(x => x.properties.municipio_norm === norm);
  const n = geojsonPontos.features.filter(x => x.properties.municipio_norm === norm).length;
  const vz = $('#hub-vazio');
  if (n === 0) {
    vz.style.display = '';
    vz.innerHTML = `<div class="vazio">Nenhuma empresa ou usina mapeada em <b>${nome}</b> nesta base.</div>`;
  } else vz.style.display = 'none';
  if (f) map.fitBounds(limites(f), {padding: paddingMapa(), maxZoom: 14, duration: 600});
}

/* ================= troca de tema ================= */
const TEMAS = {
  hub: {titulo: 'Hub Circular'},
  tratamento: {titulo: 'Tratamento de resíduos'},
  biologico: {titulo: 'Ciclo biológico'},
  reuso: {titulo: 'Reuso'},
  contexto: {titulo: 'Contexto do município'},
};

/* ---------- carga sob demanda dos pontos de reuso ----------
   Em file:// o fetch é bloqueado pela política de origem do navegador, e a
   mensagem padrão ("Failed to fetch") não diz nada a quem só abriu o arquivo com
   dois cliques. Por isso o caso é detectado e explicado. */
function carregarReuso() {
  if (reusoCarregado || reusoCarregando) return;
  const aviso = $('#carregando-reuso');
  if (location.protocol === 'file:') {
    aviso.style.display = '';
    aviso.innerHTML = 'Os pontos de reuso ficam num arquivo separado e o navegador '
      + 'não permite abri-lo a partir do disco. Publique o mapa, ou rode '
      + '<code>python3 -m http.server</code> na pasta e acesse por '
      + '<code>localhost</code>.';
    return;
  }
  reusoCarregando = true;
  aviso.style.display = '';
  aviso.textContent = 'Baixando os pontos de reuso…';
  fetch('pontos_ampliacao.json')
    .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(c => {
      geojsonReuso = expandePontos(c);
      map.getSource('reuso').setData(geojsonReuso);
      reusoCarregado = true;
      aviso.style.display = 'none';
      aplicarFiltros();
    })
    .catch(err => {
      aviso.style.display = '';
      aviso.innerHTML = 'Não foi possível baixar <code>pontos_ampliacao.json</code> ('
        + err.message + '). O arquivo precisa estar na mesma pasta do mapa.';
    })
    .finally(() => { reusoCarregando = false; });
}

function trocarTema(novo) {
  if (novo === tema) return;
  tema = novo;
  popRegiao.remove(); popPonto.remove();
  document.querySelectorAll('.aba').forEach(a => a.classList.toggle('ativa', a.dataset.tema === novo));
  document.querySelectorAll('.painel-tema').forEach(p => p.style.display = p.dataset.tema === novo ? '' : 'none');
  $('#painel-titulo').textContent = TEMAS[novo].titulo;

  const ehHub = novo === 'hub';
  const ehCtx = novo === 'contexto';
  const ehReuso = novo === 'reuso';
  const ehPontos = novo === 'tratamento' || novo === 'biologico';

  // hub
  ['ra-fill', 'ra-hachura', 'ra-linha', 'mun-fill', 'mun-hachura', 'mun-linha',
   'mun-zerofalso', 'pontos-hub'].forEach(id => vis(id, false));
  vis('ctx-fill', ehCtx); vis('ctx-linha', ehCtx);
  if (!ehCtx) vis('coops-pontos', false);
  vis('pontos-tema', ehPontos && modo === 'pontos');
  vis('calor-tema', ehPontos && modo === 'calor');
  vis('pontos-reuso', ehReuso && modo === 'pontos');
  vis('calor-reuso', ehReuso && modo === 'calor');
  sincronizaPictogramas();

  if (ehHub) { visibilidadeHub(); }
  if (ehReuso) { carregarReuso(); aplicarFiltros(); }
  if (ehPontos) {
    map.setPaintProperty('pontos-tema', 'circle-color', novo === 'biologico'
      ? matchCiclo : corDoTratamento());
    // no ciclo biológico o raio conta potência: uma usina de 300 MW não pode ter o
    // mesmo peso visual de uma de 0,5 MW
    map.setPaintProperty('pontos-tema', 'circle-radius', novo === 'biologico'
      ? ['interpolate', ['linear'], ['zoom'],
          6, ['interpolate', ['linear'], ['get', 'mw'], 0, 3.5, 100, 11],
          12, ['interpolate', ['linear'], ['get', 'mw'], 0, 7, 100, 26]]
      : ['interpolate', ['linear'], ['zoom'], 6, 2.6, 10, 4.5, 15, 9]);
    aplicarFiltros();
  }
  if (ehCtx) aplicarContexto();
  atualizarMinimapa();

  // cada tema tem um escopo natural: o hub retoma onde o drill-down parou, os demais
  // são visões estaduais (ou da RA filtrada). Sem isto o mapa herdava o enquadramento
  // do tema anterior e o estado aparecia minúsculo num canto.
  if (!ehHub) {
    const fs = filtroRA
      ? geojsonMun.features.filter(f => f.properties.regiao_administrativa === filtroRA)
      : null;
    if (fs && fs.length) map.fitBounds(limitesDe(fs), {padding: paddingMapa(), maxZoom: 10, duration: 500});
    else enquadrarEstado(true);
  }
}

/* ================= contexto ================= */
/* Bloco de resíduos do popup. Mostra sempre a massa e o destino, porque é o que
   situa o município, e destaca a variável que está pintando o mapa. Campo sem
   dado é dito como tal, nunca como zero: município que não respondeu ao SINISA
   não é município com recuperação nula. */
function blocoResiduos(p) {
  if (p.rsu_t_dia == null && p.cooperativas == null) return '';
  const L = [];
  if (p.rsu_t_dia != null) {
    L.push(`<b>${num(p.rsu_t_dia, 2)} t/dia</b> de resíduo urbano`
      + (p.populacao ? ` · ${num(p.rsu_t_dia * 1000 / p.populacao, 2)} kg/hab.dia` : ''));
  }
  if (p.iqr_2025 != null) L.push(`aterro com IQR <b>${num(p.iqr_2025, 1)}</b>`);
  if (p.dispoe_em) {
    // 'Adamantina - A.P.' no município de Adamantina é aterro particular DENTRO
    // do próprio território, não disposição em outro município
    const local = p.dispoe_em.split(' - ')[0].trim();
    L.push(local.toLowerCase() === String(p.nome).toLowerCase()
      ? `dispõe em aterro particular no próprio município`
      : `dispõe em <b>${p.dispoe_em}</b>`);
  }
  if (p.respondeu_sinisa === 'sim') {
    L.push(`coleta seletiva em <b>${num(p.cobertura_seletiva, 1)}%</b> da população`);
    L.push(`recuperação de <b>${num(p.recuperacao_total, 2)}%</b> do coletado`);
  } else if (p.respondeu_sinisa === 'nao') {
    L.push('<i>não respondeu ao SINISA 2024</i>');
  }
  L.push(p.cooperativas
    ? `<b>${p.cooperativas}</b> organização(ões) de catadores`
    : 'nenhuma organização de catadores cadastrada');
  return `<hr style="border:0;border-top:1px solid #eee;margin:7px 0">`
    + L.map(t => `<p class="pop-ano">${t}</p>`).join('');
}

let varCtx = 'populacao';

/* Escalas do tema Contexto. Uma entrada por variável, em vez do encadeado de
   ternários que havia aqui: com seis variáveis aquilo fica ilegível e é onde um
   campo errado passa sem ninguém ver.
   'log' marca as variáveis cuja distribuição é tão assimétrica que a cor só
   informa em escala logarítmica — população (de 800 a 11 milhões) e massa de RSU
   (de 0,5 a 11.553 t/dia). Nas demais a interpolação é linear. */
const ESCALAS_CTX = {
  populacao: {campo: 'populacao', log: true,
    paradas: [[3, '#EDF8E9'], [4, '#BAE4B3'], [4.7, '#74C476'], [5.5, '#31A354'], [7, '#006D2C']]},
  idhm: {campo: 'idhm',
    paradas: [[0.60, '#B00020'], [0.68, '#E65100'], [0.74, '#F5C518'], [0.80, '#8BC34A'], [0.86, '#1B5E20']]},
  // densidade em log: vai de 3,5 hab/km² (Iporanga) a 14.000 (Taboão da Serra),
  // quatro ordens de grandeza — em escala linear o estado inteiro sairia branco
  densidade: {campo: 'densidade', log: true,
    paradas: [[0.7, '#F7FCFD'], [1.3, '#BFD3E6'], [1.9, '#8C96C6'], [2.6, '#8856A7'], [3.4, '#810F7C']]},
  // pessoal ocupado na indústria: de 0 (4 municípios) a 392.370 (capital), cinco
  // ordens de grandeza — a escala tem de ser log, como a de densidade
  industria: {campo: 'industria_po', log: true,
    paradas: [[1.3, '#FFF7EC'], [2.3, '#FDD49E'], [3.2, '#FC8D59'], [4.1, '#D7301F'], [5.2, '#7F0000']]},
  rsu: {campo: 'rsu_t_dia', log: true,
    paradas: [[0, '#FFF5EB'], [1, '#FDD0A2'], [1.7, '#FD8D3C'], [2.5, '#D94801'], [3.5, '#7F2704']]},
  iqr: {campo: 'iqr_2025',
    paradas: [[2, '#B00020'], [5, '#E65100'], [7, '#F5C518'], [8.5, '#8BC34A'], [9.5, '#1B5E20']]},
  seletiva: {campo: 'cobertura_seletiva',
    paradas: [[0, '#F7F4F9'], [25, '#D4B9DA'], [50, '#C994C7'], [75, '#DF65B0'], [100, '#980043']]},
  recuperacao: {campo: 'recuperacao_total',
    paradas: [[0, '#F7FCF0'], [1, '#CCEBC5'], [3, '#7BCCC4'], [8, '#2B8CBE'], [20, '#084081']]},
  cooperativas: {campo: 'cooperativas', degrau: true,
    paradas: [[0, '#eeeeee'], [1, '#C7E9C0'], [2, '#74C476'], [4, '#238B45'], [8, '#00441B']]},
};
const SEM_DADO = '#e0e0e0';

function aplicarContexto() {
  if (!map.getLayer('ctx-fill')) return;
  const esc = ESCALAS_CTX[varCtx];
  const valor = esc.log
    ? ['log10', ['max', ['get', esc.campo], 1]]
    : ['get', esc.campo];
  // 'step' para contagem (número inteiro de cooperativas, sem meio-tom);
  // 'interpolate' para medidas contínuas
  const rampa = esc.degrau
    ? ['step', ['get', esc.campo], esc.paradas[0][1],
        ...esc.paradas.slice(1).flatMap(([v, c]) => [v, c])]
    : ['interpolate', ['linear'], valor,
        ...esc.paradas.flatMap(([v, c]) => [v, c])];
  map.setPaintProperty('ctx-fill', 'fill-color',
    ['case', ['==', ['get', esc.campo], null], SEM_DADO, rampa]);
  // os pontos das cooperativas só fazem sentido sobre o mapa de cooperativas
  vis('coops-pontos', tema === 'contexto' && varCtx === 'cooperativas');
  document.querySelectorAll('[data-ctxleg]').forEach(e => {
    e.style.display = e.dataset.ctxleg === varCtx ? '' : 'none';
  });
}

/* ============ pictogramas desenhados no mapa ============
   O MapLibre não desenha SVG: uma camada `symbol` referencia imagens de bitmap
   registradas por addImage(). Então cada pictograma é rasterizado uma vez, aqui
   no navegador, a partir do mesmo <symbol> que a legenda e o popup usam — não há
   um segundo conjunto de desenhos que possa divergir do primeiro.

   O marcador repete o disco da legenda: círculo na cor da categoria, traço branco
   por cima. A cor continua sendo o código principal; o ícone acrescenta o "o quê"
   sem trocar o "qual".

   POR QUE SÓ A PARTIR DE UM ZOOM. No enquadramento do estado um ponto tem 2,6 px
   de raio: um pictograma ali vira borrão e, pior, 84 mil símbolos sobrepostos
   apagam a leitura de densidade, que é o que a visão do estado existe para
   mostrar. Então abaixo de ZOOM_PICTOGRAMA ficam as bolinhas e acima ficam os
   ícones — as camadas se revezam por minzoom/maxzoom, nunca desenham juntas. */
const ZOOM_PICTOGRAMA = 11;
const LADO_PICTOGRAMA = 64;   // px do bitmap; 2x para não serrilhar em tela retina

function svgDoPictograma(tipo, cor) {
  const sym = document.getElementById('ic-' + tipo);
  if (!sym) return null;
  return '<svg xmlns="http://www.w3.org/2000/svg" width="' + LADO_PICTOGRAMA
    + '" height="' + LADO_PICTOGRAMA + '" viewBox="0 0 24 24">'
    + '<circle cx="12" cy="12" r="11" fill="' + cor + '" stroke="#fff" stroke-width="1.6"/>'
    + '<g fill="none" stroke="#fff" stroke-width="2.1" stroke-linecap="round"'
    + ' stroke-linejoin="round" transform="translate(12 12) scale(.58) translate(-12 -12)">'
    + sym.innerHTML + '</g></svg>';
}

function preparaPictogramas() {
  const tarefas = Object.keys(COR_TIPO).map(tipo => new Promise(resolve => {
    const svg = svgDoPictograma(tipo, COR_TIPO[tipo]);
    if (!svg) return resolve(false);
    const img = new Image(LADO_PICTOGRAMA, LADO_PICTOGRAMA);
    img.onload = () => {
      const c = document.createElement('canvas');
      c.width = c.height = LADO_PICTOGRAMA;
      c.getContext('2d').drawImage(img, 0, 0, LADO_PICTOGRAMA, LADO_PICTOGRAMA);
      const dados = c.getContext('2d').getImageData(0, 0, LADO_PICTOGRAMA, LADO_PICTOGRAMA);
      if (!map.hasImage('pic-' + tipo)) map.addImage('pic-' + tipo, dados, {pixelRatio: 2});
      resolve(true);
    };
    img.onerror = () => resolve(false);
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  }));
  return Promise.all(tarefas);
}

/* Qual pictograma cada ponto usa, como expressão do MapLibre. É a mesma regra de
   tipoDoPonto() no popup; aqui ela precisa ser expressão porque roda na GPU.
   Os pontos de reuso têm propriedades enxutas e não trazem camada nem setor, daí
   o coalesce em tudo. */
const EXPR_TIPO = ['concat', 'pic-', ['case',
  ['!=', ['coalesce', ['get', 'reuso'], ''], ''], ['coalesce', ['get', 'reuso'], ''],
  ['==', ['coalesce', ['get', 'setor'], ''], 'energia'], ['coalesce', ['get', 'ciclo'], ''],
  ['coalesce', ['get', 'camada'], '']]];

/* Abrir a ficha do estabelecimento e mostrar a mãozinha. Vale para as bolinhas
   E para os pictogramas: a partir de ZOOM_PICTOGRAMA as bolinhas são removidas
   do mapa (ver setLayerZoomRange logo abaixo) e só o pictograma fica na tela.
   Até 29/11/2026 só as bolinhas tinham clique, então o mapa ficava mudo
   justamente quando a pessoa chegava perto o bastante para ver o ícone. */
function ligaPonto(id) {
  map.on('click', id, e => {
    popPonto.setLngLat(e.features[0].geometry.coordinates)
      .setHTML(htmlPonto(e.features[0].properties)).addTo(map);
  });
  map.on('mouseenter', id, () => map.getCanvas().style.cursor = 'pointer');
  map.on('mouseleave', id, () => map.getCanvas().style.cursor = '');
}

function adicionaCamadasPictograma() {
  const comum = {
    'icon-image': EXPR_TIPO,
    // sem colisão: o MapLibre esconderia os símbolos sobrepostos e, em região
    // adensada, o mapa ficaria com menos pontos do que o painel diz haver
    'icon-allow-overlap': true,
    'icon-ignore-placement': true,
    // o bitmap tem 64 px a pixelRatio 2, ou seja 32 px de base: estes fatores dão
    // 17 px no limiar, 23 px em z14 e 30 px em z17, sem ampliar a imagem
    'icon-size': ['interpolate', ['linear'], ['zoom'],
                  ZOOM_PICTOGRAMA, 0.52, 14, 0.72, 17, 0.95],
  };
  map.addLayer({id: 'pic-tema', type: 'symbol', source: 'pontos',
                minzoom: ZOOM_PICTOGRAMA, layout: {...comum, visibility: 'none'}});
  map.addLayer({id: 'pic-reuso', type: 'symbol', source: 'reuso',
                minzoom: ZOOM_PICTOGRAMA, layout: {...comum, visibility: 'none'}});
  map.addLayer({id: 'pic-hub', type: 'symbol', source: 'pontos',
                minzoom: ZOOM_PICTOGRAMA,
                filter: ['==', ['get', 'municipio_norm'], '__nada__'],
                layout: {...comum, visibility: 'none'}});
  // as bolinhas somem onde os pictogramas entram — e por isso o clique precisa
  // acompanhar: estas camadas nascem aqui, depois do bloco de interação
  ['pic-tema', 'pic-reuso', 'pic-hub'].forEach(ligaPonto);
  ['pontos-tema', 'pontos-reuso', 'pontos-hub'].forEach(id => {
    if (map.getLayer(id)) map.setLayerZoomRange(id, 0, ZOOM_PICTOGRAMA);
  });
  pictogramasProntos = true;
  sincronizaPictogramas();
}

/* Cada camada de pictograma acompanha a bolinha correspondente: mesma
   visibilidade e mesmo filtro. Chamada sempre que um dos dois muda. */
/* Quando o pictograma PODE substituir a bolinha.
   O pictograma mostra o TIPO de atividade e nada mais: o disco é rasterizado
   uma vez, com a cor da camada, e tem tamanho fixo. Então ele só pode tomar o
   lugar da bolinha quando a bolinha também não estiver codificando outra coisa.
   Dois casos em que ela está, e nos quais trocar perde informação sem avisar:

   - Ciclo biológico: o raio cresce com a potência outorgada. Trocado pelo
     pictograma, uma usina de 100 MW e uma de 0 MW viram o mesmo ícone de
     16,6 px — e a de 100 MW, que vinha de 47 px de diâmetro, ENCOLHE ao se
     dar mais zoom nela.
   - Tratamento colorido por categoria, tipo ou porte: a cor da bolinha é a
     variável escolhida no seletor. O pictograma pinta sempre por camada da
     cadeia, então acima do zoom 11 o mapa passava a pintar por uma coisa com a
     legenda explicando outra — exatamente o estado que aplicarCorTrat existe
     para impedir. */
function pictogramaPodeSubstituir() {
  if (tema === 'biologico') return false;
  if (tema === 'tratamento' && corTrat !== 'camada') return false;
  return true;
}

function sincronizaPictogramas() {
  if (!pictogramasProntos) return;
  const substitui = pictogramaPodeSubstituir();
  const par = {'pic-tema': 'pontos-tema', 'pic-reuso': 'pontos-reuso',
               'pic-hub': 'pontos-hub'};
  for (const [pic, bolinha] of Object.entries(par)) {
    if (!map.getLayer(pic) || !map.getLayer(bolinha)) continue;
    // a bolinha some no zoom do pictograma só quando ele de fato a substitui
    map.setLayerZoomRange(bolinha, 0, substitui ? ZOOM_PICTOGRAMA : 24);
    if (!substitui) { vis(pic, false); continue; }
    // O pictograma espelha a bolinha, e SÓ. O `&& modo === 'pontos'` que havia
    // aqui era redundante para pic-tema e pic-reuso — a visibilidade das duas
    // bolinhas já carrega esse teste — e destrutivo para pic-hub, que é a única
    // sem botão Pontos/Densidade: com o modo 'calor' herdado de outro tema, o
    // nível município ficava SEM NADA acima do zoom 11 (a bolinha some por
    // setLayerZoomRange, o pictograma nunca aparecia e o Hub não desenha calor),
    // e irMunicipio enquadra em zoom 14, bem dentro dessa faixa. O painel seguia
    // dizendo quantos estabelecimentos havia, e a tela, vazia, dizia que não.
    vis(pic, map.getLayoutProperty(bolinha, 'visibility') !== 'none');
    const f = map.getFilter(bolinha);
    map.setFilter(pic, f === undefined ? null : f);
  }
}
let pictogramasProntos = false;

/* ================= montagem ================= */
function iniciar() {
  registraHachura('hach-leve', 32, 3, 0.6, 2);
  registraHachura('hach-forte', 32, 4, 0.9, 4);
  registraPontilhado('pontilhado', 18, 2.6, 0.95);

  map.addSource('ra', {type: 'geojson', data: geojsonRA});
  map.addSource('mun', {type: 'geojson', data: geojsonMun});
  map.addSource('pontos', {type: 'geojson', data: geojsonPontos});

  const hachPaint = {
    'fill-pattern': ['match', ['get', 'listras'], 'forte', 'hach-forte', 'hach-leve'],
    'fill-opacity': 0.85,
  };

  map.addLayer({id: 'ctx-fill', type: 'fill', source: 'mun',
    paint: {'fill-color': '#e0e0e0', 'fill-opacity': 0.8}, layout: {visibility: 'none'}});
  map.addLayer({id: 'ctx-linha', type: 'line', source: 'mun',
    paint: {'line-color': '#fff', 'line-width': 0.5}, layout: {visibility: 'none'}});

  // organizações de catadoras e catadores (SINIR). Entram como camada própria,
  // separada dos pontos de empresa, porque são outra natureza de agente: o raio
  // cresce com o número de associados, que é o que mede o porte de uma
  // cooperativa — não o faturamento, que ela não declara.
  map.addSource('coops', {type: 'geojson', data: geojsonCoops});
  map.addLayer({id: 'coops-pontos', type: 'circle', source: 'coops',
    layout: {visibility: 'none'},
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'],
        5, ['interpolate', ['linear'], ['coalesce', ['get', 'associados'], 10], 0, 3, 50, 5, 300, 8],
        11, ['interpolate', ['linear'], ['coalesce', ['get', 'associados'], 10], 0, 6, 50, 11, 300, 20]],
      'circle-color': '#F57C00',
      'circle-opacity': 0.85,
      'circle-stroke-width': 1.2,
      'circle-stroke-color': '#fff',
    }});

  map.addLayer({id: 'ra-fill', type: 'fill', source: 'ra',
    paint: {'fill-color': matchClasse, 'fill-opacity': OP_CHEIA}});
  map.addLayer({id: 'ra-hachura', type: 'fill', source: 'ra',
    filter: ['!=', ['get', 'listras'], 'liso'], paint: hachPaint});
  map.addLayer({id: 'ra-linha', type: 'line', source: 'ra',
    paint: {'line-color': '#fff', 'line-width': 1.5}});

  map.addLayer({id: 'mun-fill', type: 'fill', source: 'mun',
    paint: {'fill-color': matchClasse, 'fill-opacity': OP_CHEIA}, layout: {visibility: 'none'}});
  map.addLayer({id: 'mun-hachura', type: 'fill', source: 'mun',
    filter: ['!=', ['get', 'listras'], 'liso'], paint: hachPaint, layout: {visibility: 'none'}});
  // "sem registro geocodificado" != "sem nada": o pontilhado separa os dois casos
  map.addLayer({id: 'mun-zerofalso', type: 'fill', source: 'mun',
    filter: ['==', ['get', 'sem_pin'], true],
    paint: {'fill-pattern': 'pontilhado', 'fill-opacity': 0.9}, layout: {visibility: 'none'}});
  map.addLayer({id: 'mun-linha', type: 'line', source: 'mun',
    paint: {'line-color': '#fff', 'line-width': 1}, layout: {visibility: 'none'}});

  map.addLayer({id: 'calor-tema', type: 'heatmap', source: 'pontos',
    paint: {
      'heatmap-weight': 0.6,
      'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 5, 1, 12, 3],
      'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 5, 14, 12, 34],
      'heatmap-opacity': ['interpolate', ['linear'], ['zoom'], 5, 0.85, 13, 0.5],
      'heatmap-color': ['interpolate', ['linear'], ['heatmap-density'],
        0, 'rgba(0,0,0,0)', 0.2, '#C8E6C9', 0.4, '#81C784', 0.6, '#F9A825',
        0.8, '#E65100', 1, '#B00020'],
    }, layout: {visibility: 'none'}});

  map.addLayer({id: 'pontos-tema', type: 'circle', source: 'pontos',
    paint: {'circle-color': matchCamada, 'circle-opacity': 0.82,
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 2.6, 10, 4.5, 15, 9],
      'circle-stroke-width': 0.5, 'circle-stroke-color': '#fff'},
    layout: {visibility: 'none'}});

  // fonte do tema Reuso: entra vazia e recebe os dados no primeiro acesso
  map.addSource('reuso', {type: 'geojson', data: geojsonReuso});
  map.addLayer({id: 'calor-reuso', type: 'heatmap', source: 'reuso',
    paint: {
      'heatmap-weight': 0.6,
      'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 5, 1, 12, 3],
      'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 5, 14, 12, 34],
      'heatmap-opacity': ['interpolate', ['linear'], ['zoom'], 5, 0.85, 13, 0.5],
      'heatmap-color': ['interpolate', ['linear'], ['heatmap-density'],
        0, 'rgba(0,0,0,0)', 0.2, '#C8E6C9', 0.4, '#81C784', 0.6, '#F9A825',
        0.8, '#E65100', 1, '#B00020'],
    }, layout: {visibility: 'none'}});
  map.addLayer({id: 'pontos-reuso', type: 'circle', source: 'reuso',
    paint: {'circle-color': matchReuso, 'circle-opacity': 0.8,
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 2, 10, 3.6, 15, 7.5],
      'circle-stroke-width': 0.4, 'circle-stroke-color': '#fff'},
    layout: {visibility: 'none'}});

  map.addLayer({id: 'pontos-hub', type: 'circle', source: 'pontos',
    filter: ['==', ['get', 'municipio_norm'], '__nada__'],
    paint: {'circle-color': matchCamada, 'circle-opacity': 0.85,
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, 3, 15, 9],
      'circle-stroke-width': 0.6, 'circle-stroke-color': '#fff'},
    layout: {visibility: 'none'}});

  visibilidadeHub();
  enquadrarEstado(false);

  /* ---- interação: hub ---- */
  const semHover = window.matchMedia('(hover: none)').matches;
  let toqueEm = null;

  map.on('mousemove', 'ra-fill', e => {
    if (tema !== 'hub') return;
    popRegiao.setLngLat(e.lngLat)
      .setHTML(htmlRegiao(e.features[0].properties, 'ra')
        + '<p class="pop-dica">Clique para abrir esta região →</p>').addTo(map);
  });
  map.on('mouseleave', 'ra-fill', () => popRegiao.remove());
  map.on('click', 'ra-fill', e => {
    if (tema !== 'hub') return;
    const p = e.features[0].properties;
    if (semHover && toqueEm !== p.regiao_administrativa) {
      toqueEm = p.regiao_administrativa;
      popRegiao.setLngLat(e.lngLat)
        .setHTML(htmlRegiao(p, 'ra') + '<p class="pop-dica">Toque de novo para abrir →</p>').addTo(map);
      return;
    }
    toqueEm = null; popRegiao.remove(); irRegiao(p.regiao_administrativa);
  });

  map.on('mousemove', 'mun-fill', e => {
    if (tema !== 'hub' || nivel !== 'regiao') return;
    popRegiao.setLngLat(e.lngLat)
      .setHTML(htmlRegiao(e.features[0].properties, 'municipio')
        + '<p class="pop-dica">Clique para ver as empresas →</p>').addTo(map);
  });
  map.on('mouseleave', 'mun-fill', () => popRegiao.remove());
  map.on('click', 'mun-fill', e => {
    if (tema !== 'hub' || nivel !== 'regiao') return;
    const p = e.features[0].properties;
    if (semHover && toqueEm !== p.municipio_norm) {
      toqueEm = p.municipio_norm;
      popRegiao.setLngLat(e.lngLat)
        .setHTML(htmlRegiao(p, 'municipio') + '<p class="pop-dica">Toque de novo para ver →</p>').addTo(map);
      return;
    }
    toqueEm = null; popRegiao.remove(); irMunicipio(p.municipio_norm, p.nome);
  });

  /* ---- interação: contexto ---- */
  /* O conteúdo saiu para uma função porque agora é usado por DOIS caminhos: o
     mouse parado em cima e o toque. Até 29/11/2026 só existia o mousemove, e
     num aparelho de toque a aba Contexto inteira ficava inerte — tocar um
     município não fazia nada, sem nenhum aviso de que não ia fazer. */
  const htmlContexto = p =>
      `<p class="pop-nome">${p.nome}</p><p class="pop-sub">${p.regiao_administrativa}</p>`
      + `<p class="pop-info">${p.populacao ? '<b>' + inteiro(p.populacao) + '</b> habitantes' : 'população não disponível'}`
      + `<span class="pop-ano"> (estimativa ${p.ano_populacao})</span></p>`
      + (p.densidade ? `<p class="pop-info"><b>${inteiro(Math.round(p.densidade))}</b> hab/km²`
          + `<span class="pop-ano"> em ${inteiro(Math.round(p.area_km2))} km²</span></p>` : '')
      + (p.industria_po != null
          ? `<p class="pop-info"><b>${inteiro(p.industria_po)}</b> ocupados na indústria`
            + `<span class="pop-ano"> em ${inteiro(p.industria_ul)} unidades (CEMPRE 2024)</span></p>`
          : (p.industria_sigilo === true || p.industria_sigilo === 'true'
              ? `<p class="pop-info">indústria <b>sob sigilo estatístico</b>`
                + `<span class="pop-ano"> — o IBGE não publica o número, o que não quer`
                + ` dizer que não haja indústria</span></p>` : ''))
      + (p.idhm ? `<p class="pop-info"><b>IDHM ${num(p.idhm, 3)}</b>`
          + `<span class="pop-ano"> (${p.ano_idhm} — o dado municipal mais recente que existe)</span></p>`
          + `<p class="pop-ano">renda ${num(p.idhm_renda,3)} · longevidade ${num(p.idhm_longevidade,3)}`
          + ` · educação ${num(p.idhm_educacao,3)}</p>` : '')
      + `<hr style="border:0;border-top:1px solid #eee;margin:7px 0">`
      + `<p class="pop-info">Serviços circulares: <b>${p.nivel} de 4</b>`
      + ` · <b>${ESTAGIO_NOMES[ESTAGIOS.indexOf(p.estagio)]}</b></p>`
      + blocoResiduos(p);

  /* A camada de cooperativas fica POR CIMA do coroplético, e o MapLibre entrega
     o evento às duas de forma independente: sem esta guarda, tocar numa
     cooperativa abria a ficha dela e a ficha do município no mesmo ponto, uma
     cobrindo a outra. Precisa valer no hover e no clique — no computador o
     mousemove já abre a ficha do município antes de qualquer toque. */
  const sobreCooperativa = e => map.getLayer('coops-pontos')
    && map.queryRenderedFeatures(e.point, {layers: ['coops-pontos']}).length > 0;

  map.on('mousemove', 'ctx-fill', e => {
    if (tema !== 'contexto' || semHover || sobreCooperativa(e)) return;
    popRegiao.setLngLat(e.lngLat).setHTML(htmlContexto(e.features[0].properties)).addTo(map);
  });
  map.on('mouseleave', 'ctx-fill', () => { if (!semHover) popRegiao.remove(); });
  // o caminho do toque: um toque abre, e o popup fica até fechar ou tocar outro
  map.on('click', 'ctx-fill', e => {
    if (tema !== 'contexto' || sobreCooperativa(e)) return;
    popRegiao.setLngLat(e.lngLat).setHTML(htmlContexto(e.features[0].properties)).addTo(map);
  });

  /* ---- interação: cooperativas de catadores ---- */
  map.on('click', 'coops-pontos', e => {
    const p = e.features[0].properties;
    const L = [];
    if (p.forma) L.push(p.forma + (p.ano ? `, desde ${p.ano}` : ''));
    if (p.associados) L.push(`<b>${inteiro(p.associados)}</b> associados`);
    // a capacidade vem vazia quando a declaração não passou no teste de
    // plausibilidade (ver extrai_sinir.py): melhor não mostrar do que mostrar
    // 80.000 t/mês numa cooperativa de 23 pessoas
    if (p.capacidade) L.push(`capacidade de <b>${num(p.capacidade, 0)} t/mês</b>`);
    if (p.materiais) L.push(`<span class="pop-ano">vende: ${p.materiais}</span>`);
    if (p.beneficiamento) L.push(`<span class="pop-ano">processa: ${p.beneficiamento}</span>`);
    if (p.atende) L.push(`<span class="pop-ano">atende também: ${p.atende}</span>`);
    if (p.log_reversa === 'sim') {
      L.push('<span class="pop-ano">participa de logística reversa'
        + (p.credito_lr === 'sim' ? ' e comercializa crédito' : '') + '</span>');
    }
    if (p.coordenada === 'estado') {
      L.push('<span class="pop-ano"><i>coordenada fora do município declarado —'
        + ' posição aproximada</i></span>');
    }
    popPonto.setLngLat(e.lngLat).setHTML(
      `<p class="pop-nome">${p.nome}</p><p class="pop-sub">${p.municipio}`
      + (p.cnpj ? ` · ${p.cnpj}` : '') + `</p>`
      + L.map(t => `<p class="pop-info">${t}</p>`).join('')
      + `<p class="pop-ano">Fonte: SINIR / MMA</p>`
    ).addTo(map);
  });
  map.on('mouseenter', 'coops-pontos', () => map.getCanvas().style.cursor = 'pointer');
  map.on('mouseleave', 'coops-pontos', () => map.getCanvas().style.cursor = '');

  /* ---- interação: pontos ----
     As camadas pic-* entram nesta lista, e não só as bolinhas. A partir de
     ZOOM_PICTOGRAMA as bolinhas são REMOVIDAS do mapa (setLayerZoomRange em
     adicionaCamadasPictograma) e quem fica na tela é o pictograma — que, sem
     handler, não abria popup nenhum. O efeito era perverso: quanto mais perto
     a pessoa chegava do estabelecimento, menos o mapa respondia. */
  ['pontos-tema', 'pontos-hub', 'pontos-reuso'].forEach(ligaPonto);
  ['ra-fill', 'mun-fill', 'ctx-fill'].forEach(id => {
    map.on('mouseenter', id, () => map.getCanvas().style.cursor = 'pointer');
    map.on('mouseleave', id, () => map.getCanvas().style.cursor = '');
  });

  // os pictogramas no mapa entram depois: dependem de rasterizar os SVGs
  preparaPictogramas().then(adicionaCamadasPictograma);

  atualizarMinimapa();
  map.resize(); map.triggerRepaint();
  let lw = 0, lh = 0, mexeu = false;
  map.on('dragstart', () => mexeu = true);
  map.on('zoomstart', ev => { if (ev.originalEvent) mexeu = true; });
  new ResizeObserver(() => {
    const el = map.getContainer();
    if (el.clientWidth === lw && el.clientHeight === lh) return;
    lw = el.clientWidth; lh = el.clientHeight;
    map.resize();
    // vale para TODOS os temas, não só o hub: o container costuma crescer depois do
    // load e o fitBounds inicial sai com zoom errado em qualquer um deles
    const noEstado = tema === 'hub' ? nivel === 'estado' : !filtroRA;
    if (noEstado && !mexeu) enquadrarEstado(false);
    atualizarMinimapa();
    map.triggerRepaint();
  }).observe(map.getContainer());
}

/* ================= controles ================= */
const abasEl = $('#abas'), abasWrap = $('#abas-wrap');
function marcarOverflow() {
  const sobra = abasEl.scrollWidth - abasEl.clientWidth;
  abasWrap.classList.toggle('tem-mais', sobra > 4 && abasEl.scrollLeft < sobra - 4);
}
abasEl.addEventListener('scroll', marcarOverflow);
window.addEventListener('resize', marcarOverflow);
marcarOverflow();

document.querySelectorAll('.aba').forEach(a =>
  a.addEventListener('click', () => {
    trocarTema(a.dataset.tema);
    // em tela estreita a aba clicada pode estar meio fora: traz ela para a vista
    a.scrollIntoView({behavior: 'smooth', block: 'nearest', inline: 'center'});
    setTimeout(marcarOverflow, 350);
  }));

$('#voltar').addEventListener('click', () => {
  nivel === 'municipio' ? irRegiao(raSel) : irEstado();
});

document.querySelectorAll('[data-camada],[data-material],[data-ciclo]').forEach(c =>
  c.addEventListener('change', () => {
    const tri = document.querySelector('[data-camada="triagem"]');
    $('#sub-materiais').classList.toggle('off', !tri.checked);
    aplicarFiltros();
  }));

document.querySelectorAll('[data-corhub]').forEach(b => b.addEventListener('click', () => {
  corHub = b.dataset.corhub;
  document.querySelectorAll('[data-corhub]').forEach(x => x.classList.toggle('on', x === b));
  visibilidadeHub();
}));

/* Quatro modos de cor no tema Tratamento. A expressão e a legenda saem da MESMA
   função, para não existir o estado em que o mapa pinta por uma coisa e a legenda
   explica outra. */
function corDoTratamento() {
  return corTrat === 'circular' ? matchCircular
       : corTrat === 'tipo' ? matchTipo
       : corTrat === 'porte' ? matchPorte
       : matchCamada;
}
function aplicarCorTrat() {
  $('#leg-circular').style.display = corTrat === 'circular' ? '' : 'none';
  $('#leg-tipo').style.display = corTrat === 'tipo' ? '' : 'none';
  $('#leg-porte').style.display = corTrat === 'porte' ? '' : 'none';
  // as camadas da cadeia só explicam a cor quando a cor É a camada; nos outros
  // modos elas continuam filtrando, e por isso o bloco permanece visível
  if (map.getLayer('pontos-tema') && tema === 'tratamento') {
    map.setPaintProperty('pontos-tema', 'circle-color', corDoTratamento());
  }
  // trocar a cor muda quem pode substituir quem: ver pictogramaPodeSubstituir()
  sincronizaPictogramas();
}
{
  const sel = $('#cor-trat');
  if (sel) sel.addEventListener('change', () => { corTrat = sel.value; aplicarCorTrat(); });
}

document.querySelectorAll('[data-modo]').forEach(b => b.addEventListener('click', () => {
  modo = b.dataset.modo;
  document.querySelectorAll('[data-modo]').forEach(x => x.classList.toggle('on', x.dataset.modo === modo));
  const ehPontos = tema === 'tratamento' || tema === 'biologico';
  vis('pontos-tema', ehPontos && modo === 'pontos');
  vis('calor-tema', ehPontos && modo === 'calor');
  vis('pontos-reuso', tema === 'reuso' && modo === 'pontos');
  vis('calor-reuso', tema === 'reuso' && modo === 'calor');
  sincronizaPictogramas();
}));

/* os checkboxes do reuso refiltram a fonte própria */
document.querySelectorAll('[data-reuso]').forEach(c =>
  c.addEventListener('change', aplicarFiltros));

document.querySelectorAll('[data-ctxvar]').forEach(b => b.addEventListener('click', () => {
  varCtx = b.dataset.ctxvar;
  document.querySelectorAll('[data-ctxvar]').forEach(x => x.classList.toggle('on', x === b));
  aplicarContexto();
}));

document.querySelectorAll('.filtro-ra').forEach(s => s.addEventListener('change', () => {
  filtroRA = s.value;
  document.querySelectorAll('.filtro-ra').forEach(o => o.value = filtroRA);
  aplicarFiltros();
  if (filtroRA) {
    const fs = geojsonMun.features.filter(f => f.properties.regiao_administrativa === filtroRA);
    if (fs.length) map.fitBounds(limitesDe(fs), {padding: paddingMapa(), maxZoom: 10, duration: 600});
  } else enquadrarEstado(true);
}));

$('#link-sem-coord').addEventListener('click', (ev) => {
  ev.preventDefault();
  const corpo = $('#corpo-sem-coord');
  const fechado = corpo.style.display === 'none';
  corpo.style.display = fechado ? '' : 'none';
  $('#ver-mais').style.display = 'none';
  if (fechado && mostradosSemCoord === 0) renderizarMaisSemCoord();
  else if (fechado) {
    const restam = listaSemCoord.length - mostradosSemCoord;
    if (restam > 0) $('#ver-mais').style.display = '';
  }
});

$('#ver-mais').addEventListener('click', renderizarMaisSemCoord);

const painel = $('#painel');
$('#recolher').addEventListener('click', e => {
  e.stopPropagation();          // senão o clique sobe para a alça e reabre a gaveta
  painel.classList.toggle('recolhido');
  painel.classList.remove('cheio');
  $('#recolher').textContent = painel.classList.contains('recolhido') ? '☰' : '✕';
  reenquadrarGaveta();
});

/* No celular o cabeçalho inteiro é a alça: um toque alterna meia altura e
   altura cheia. No computador não faz nada — lá o painel não é gaveta. */
$('#painel-topo').addEventListener('click', () => {
  if (!ehCelular()) return;
  if (painel.classList.contains('recolhido')) {
    painel.classList.remove('recolhido');
    $('#recolher').textContent = '✕';
  } else {
    painel.classList.toggle('cheio');
  }
  reenquadrarGaveta();
});

/* Girar o mapa não serve a nada aqui e tem volta difícil: a rosa dos ventos é
   um SVG fixo que não acompanha o bearing, então depois de um gesto de dois
   dedos ela passa a apontar errado — e o botão nativo que desfaz a rotação foi
   removido do NavigationControl (showCompass:false). Mais simples não deixar
   girar. */
/* Girar o mapa não serve a nada aqui e tem volta difícil: a rosa dos ventos é
   um SVG fixo que não acompanha o bearing, então depois de um gesto de dois
   dedos ela passa a apontar errado — e o botão nativo que desfaz a rotação foi
   removido do NavigationControl (showCompass:false).

   Dentro do 'load' de propósito: chamadas antes de o estilo carregar fazem o
   MapLibre recalcular a câmera cedo demais e descartar o enquadramento inicial
   com "Map cannot fit within canvas". Medido — com as travas aqui o console
   fica limpo, com elas no corpo do script o aviso aparece em todo load. */
map.once('load', () => {
  map.dragRotate.disable();               // arrastar com o botão direito
  map.touchZoomRotate.disableRotation();  // dois dedos girando
  map.keyboard.disableRotation();         // shift + setas
  map.touchPitch.disable();               // dois dedos inclinando
});

/* NOTA DE AMBIENTE (29/11/2026): servido por `python -m http.server` dentro do
   painel de preview, o MapLibre 4.7.1 escreve uma vez por carregamento "Map
   cannot fit within canvas with the given bounds, padding, and/or offset".
   NO SITE PUBLICADO o console fica limpo — verificado no GitHub Pages depois
   do deploy, em carregamentos repetidos.

   Foi investigado antes de se descobrir que era do ambiente: nenhuma das cinco
   chamadas de fitBounds é a responsável (interceptadas todas, as duas que rodam
   no load têm folga de 1056x748 px num canvas de 1440x808, e cameraForBounds
   com os mesmos argumentos devolve câmera válida), e o enquadramento final é
   correto e determinístico — zoom 6,37, centro -50,01/-22,60, estado inteiro
   visível, igual em recargas, a 1440x900, 667x375 e 375x812.

   Fica registrado para que a próxima pessoa que vir o aviso no servidor local
   não refaça a investigação: compare primeiro com o site publicado. */

/* Mexer na gaveta muda o espaço livre do mapa. Sem reenquadrar, recolher a
   gaveta deixa o estado colado no topo com meia tela de oceano embaixo.
   Só vale na abertura (Hub, nível estado): em qualquer outro lugar a pessoa
   escolheu o enquadramento dela, e mover o mapa por baixo dela seria pior.

   O atraso é maior que a transição de 0,2 s de propósito. Medir no clique dá a
   altura ANTIGA, e `transitionend` não serve como gatilho único porque o estado
   recolhido usa `height:auto`, que não anima e portanto nunca dispara o evento.

   O timer é cancelável por dois motivos: toques seguidos na alça enfileiravam um
   reenquadramento por toque, e um arrasto ou zoom feito dentro da janela de
   240 ms era atropelado pelo enquadramento que já estava a caminho. Mexeu no
   mapa, o reenquadramento é abandonado — a vontade de quem está no controle
   vale mais que a simetria da tela. */
let tGaveta = null;
function reenquadrarGaveta() {
  clearTimeout(tGaveta);
  if (tema !== 'hub' || nivel !== 'estado') return;
  tGaveta = setTimeout(() => enquadrarEstado(true), 240);
}
['dragstart', 'zoomstart', 'rotatestart'].forEach(
  ev => map.on(ev, () => clearTimeout(tGaveta)));

/* ================= modo totem =================
   Num totem de estande ninguém "fecha" o mapa: cada visitante encontra a tela
   como o anterior deixou, e depois de meia hora ele está parado num município
   qualquer, com um popup aberto. O reset por inatividade devolve a tela inicial.

   Fica atrás de ?totem=1 de propósito. Ligado para todo mundo, ele apagaria o
   que alguém está lendo no celular enquanto lê — num totem isso é a função, no
   telefone de uma pessoa é um defeito. O minuto é configurável pela mesma URL
   (?totem=5), para ajustar no dia conforme o ritmo do estande.

   No palco não atrapalha: quem apresenta mexe no mapa o tempo todo, e qualquer
   toque, clique, tecla ou rolagem rearma a contagem. */
const _par = new URLSearchParams(location.search);
const MODO_TOTEM = _par.has('totem');
if (MODO_TOTEM) {
  const min = parseFloat(_par.get('totem'));
  const esperaMs = (Number.isFinite(min) && min > 0 ? min : 3) * 60000;
  document.documentElement.classList.add('totem');
  let tOcioso = null;
  const reiniciar = () => {
    popPonto.remove(); popRegiao.remove();
    if (tema !== 'hub') trocarTema('hub');
    irEstado();
    if (ehCelular()) {
      painel.classList.remove('recolhido', 'cheio');
      $('#recolher').textContent = '✕';
    }
  };
  const rearmar = () => { clearTimeout(tOcioso); tOcioso = setTimeout(reiniciar, esperaMs); };
  ['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(
    ev => document.addEventListener(ev, rearmar, {passive: true}));
  rearmar();
}

/* ================= vista por URL =================
   ?tema=hub|tratamento|biologico|reuso|contexto   e   ?modo=pontos|calor

   Existe por causa das páginas da primeira entrega. `mapa_calor.html` passou a
   redirecionar para cá, e jogar quem clicou em "Mapa de calor" na tela inicial
   do Hub faria a pessoa concluir que o recurso foi removido — ela precisa cair
   no mapa de calor, não no mapa.

   Aplica CLICANDO nos próprios botões em vez de reimplementar a troca: assim a
   aba, a legenda, os filtros e os pictogramas passam exatamente pelo caminho do
   clique humano, e este bloco não precisa ser mantido em sincronia com
   trocarTema() nem com o manipulador de [data-modo]. O preço é depender do DOM
   dos botões, que é mais estável aqui do que a lógica que eles disparam.

   O botão de modo existe em três painéis (tratamento, biológico e reuso), e só
   o do tema ativo está visível — por isso o offsetParent, depois do clique na
   aba. Tema sem botão de modo (Hub, Contexto) simplesmente ignora ?modo. */
function vistaDaURL() {
  const t = _par.get('tema');
  if (t) {
    const aba = document.querySelector('.aba[data-tema="' + t + '"]');
    if (aba) aba.click();
  }
  const m = _par.get('modo');
  if (m) {
    const bt = [...document.querySelectorAll('[data-modo="' + m + '"]')]
                 .find(b => b.offsetParent !== null);
    if (bt) bt.click();
  }
}
if (_par.has('tema') || _par.has('modo')) {
  if (map.loaded()) vistaDaURL();
  else map.once('load', vistaDaURL);
}

$('#ver-estado').addEventListener('click', () => {
  popPonto.remove(); popRegiao.remove();
  // no Hub precisa subir o nível, senão o mapa mostra o estado e o painel
  // continua falando de um município; nos outros temas basta reenquadrar,
  // preservando os filtros que a pessoa escolheu
  if (tema === 'hub' && nivel !== 'estado') irEstado();
  else enquadrarEstado(true);
});

// o "ver o cruzamento" da abertura leva ao tema onde ele está inteiro
const _cruzLink = $('#ir-cruzamento');
if (_cruzLink) _cruzLink.addEventListener('click', () => {
  trocarTema('contexto');
  // trocar de aba não basta: o cruzamento fica abaixo da dobra do painel, e sem
  // rolar até ele o link entrega "Perfil do município" em vez da resposta
  const alvo = document.querySelector('.painel-tema[data-tema="contexto"] .kpis');
  if (alvo) alvo.scrollIntoView({block: 'start', behavior: 'smooth'});
});

if (map.isStyleLoaded()) iniciar(); else map.once('style.load', iniciar);
'''

# decimais formatados em variável separada — encadear .replace('.', ',') na frase
# inteira trocaria também os pontos finais da prosa
# Apurado do resultado, nao escrito a mao: a base do CNPJ e atualizada e numero
# fixo na prosa mente em silencio quando ela muda (ver stats_geocodificacao.py).
from stats_geocodificacao import apura as _apura_geo
_GEO = _apura_geo()
TOTAL_BASE = _GEO['total']
_n_usinas = sum(1 for f in D['pontos']['features']
                if f['properties'].get('setor') == 'energia')
_pct_geral = f'{100 * total_sem_coord / TOTAL_BASE:.0f}'
_pct_melhor = f'{melhor_d["pct"]:.1f}'.replace('.', ',')
_pct_pior = f'{pior_d["pct"]:.1f}'.replace('.', ',')
bloco_vazio = ('' if not n_zeros_falsos else f'''
          <div class="secao">Como ler o vazio</div>
          <div class="leg-item"><span class="sw sw-zerofalso"></span>
            <span class="leg-txt">Conta no índice, mas <b>sem ponto no mapa</b><span
            class="leg-sub">o endereço não foi localizado — {n_zeros_falsos} municípios</span></span></div>''')

# A nota fala do MAPA PRINCIPAL, que são duas bases. Usar só a de resíduos dava
# "100,0% estão no mapa" (arredondamento de 99,96%) e "Restam 6" — enquanto a
# lista que o próprio app exibe logo abaixo tem 11, os 6 de resíduos mais 5 da
# ampliação. Duas decimais, porque com uma o número vira 100,0% e se contradiz.
_n_fora_mapa = len(D['sem_coordenada'])
_n_base_mapa = len(D['pontos']['features']) - _n_usinas + _n_fora_mapa
_pct_coord = f'{100 * (_n_base_mapa - _n_fora_mapa) / _n_base_mapa:.2f}'.replace('.', ',')
# A conta precisa FECHAR na frase. Dizer "não localizou 2.597, recuperou 2.591,
# restam 11" soma duas bases sem avisar: 2.597−2.591 dá 6, que são os de resíduos;
# os outros 5 vêm da ampliação. E "listados aqui embaixo" apontava para o vazio na
# tela de abertura, onde a lista é de propósito vazia — ela é por recorte.
_fora_res = _GEO['sem_coord']
_fora_ampl = _n_fora_mapa - _fora_res
import collections as _col_app
_PREC_APP = _col_app.Counter(f['properties'].get('aprox', '')
                             for f in D['pontos']['features']
                             if f['properties'].get('setor') != 'energia')
_tot_prec = sum(_PREC_APP.values())
_pct_num = f'{100 * (_PREC_APP["num"] + _PREC_APP[""]) / _tot_prec:.1f}'.replace('.', ',')
nota_vies = (
    f'<b>{_pct_coord}% dos estabelecimentos estão no mapa.</b> Na base de resíduos, o '
    f'Nominatim/OpenStreetMap não localizou {milhar(_GEO["faltou_apos_primeira"])} endereços '
    f'de cidades pequenas do interior; uma segunda passada por CEP (BrasilAPI, com a '
    f'coordenada validada contra o polígono do município) recuperou '
    f'{milhar(_GEO["segunda_passada"])} e deixou {milhar(_fora_res)}. Com '
    f'{milhar(_fora_ampl)} da base de ampliação, são <b>{milhar(_n_fora_mapa)}</b> fora do '
    f'mapa, que aparecem nomeados aqui quando você abre a região ou o município deles.<br><br>'
    f'<b>{_pct_num}% dos pontos estão no endereço com número.</b> O resto cai na rua certa '
    f'sem o número, no centro da área do CEP ou no centro do município — o popup de cada '
    f'ponto diz qual é o caso dele.')

# O número honesto fica visível com o bloco fechado: quem só passa os olhos vê
# que 99,95% estão no mapa, e quem quer o método abre.
# Os dois números juntos, não só o lisonjeiro: estar no mapa e estar no endereço
# certo são perguntas diferentes, e a segunda é a que tem a resposta pior.
resumo_qualidade = (f'Qualidade da localização — {_pct_coord}% no mapa, '
                    f'{_pct_num}% no endereço exato')

# ---------- cartão de abertura do Hub ----------
# A primeira tela abria na legenda ("Escala 0-4", "Maturidade da região (média)"),
# que é vocabulário de quem fez o mapa, não de quem olha. Num evento isso custa os
# primeiros segundos, que são os únicos garantidos. O cartão diz o ACHADO antes da
# régua — e o achado é o mesmo que a análise estratégica defende: a infraestrutura
# existe em toda região e falta dentro delas.
#
# Todos os números saem do dado, nenhum é digitado: se a base mudar, a frase muda
# junto. Por isso também o texto é condicional — "todas as 16 regiões" vira "14 das
# 16" sozinho se o dia chegar.
_dist_mun = mat['dist_municipal']
N_MUN_TOTAL = mat['total_municipios']
N_MUN_COMPLETOS = _dist_mun[4]
N_MUN_ZERO = _dist_mun[0]
# A conta por RA vem de maturidade.apura(), a mesma fonte que o relatório de
# entrega lê. Já o DENOMINADOR vem da malha, não do dict: o dict é um GROUP BY
# sobre o cadastro, então uma RA sem nenhum estabelecimento simplesmente não
# apareceria nele — e "16 de 16" continuaria verdadeiro num estado que tivesse
# perdido uma região inteira.
_SRV_RA = mat['servicos_por_ra']
N_RA_TOTAL = len(geojson_ra['features'])
N_RA_3MAIS = sum(1 for f in geojson_ra['features']
                 if _SRV_RA.get(f['properties']['regiao_administrativa'], 0) >= 3)

aba_contexto = '''
      <button class="aba" data-tema="contexto">Contexto
        <span class="aba-sub">__SUB_CTX__</span></button>''' if TEM_CONTEXTO else ''

aba_contexto = aba_contexto.replace(
    '__SUB_CTX__',
    'População, IDH, resíduos e catadores' if TEM_RESIDUOS else 'População e IDH')

painel_contexto = '''
      <div class="painel-tema" data-tema="contexto" style="display:none">
        <div class="secao" style="margin-top:0">Perfil do município</div>
        <div class="seg" style="margin-bottom:6px">
          <button data-ctxvar="populacao" class="on">População</button>
          <button data-ctxvar="densidade">Densidade</button>
          <button data-ctxvar="idhm">IDHM</button>
        </div>
        <!-- segunda fileira: quatro botões não cabem nos 326px do painel -->
        <div class="seg" style="margin-bottom:10px">
          <button data-ctxvar="industria">Polos industriais</button>
        </div>__GRUPO_RES__
        <div class="secao">Escala</div>
        <div data-ctxleg="populacao">
          __LEG_POP__
        </div>
        <div data-ctxleg="densidade" style="display:none">
          __LEG_DENS__
        </div>
        <div data-ctxleg="idhm" style="display:none">
          __LEG_IDH__
        </div>
        <div data-ctxleg="industria" style="display:none">
          __LEG_IND__
          <p class="nota">Pessoal ocupado na indústria de transformação (seção C da
          CNAE), do Cadastro Central de Empresas do IBGE, __ANO_IND__. São
          __PO_IND__ postos em __UL_IND__ unidades locais no estado.</p>
          <p class="nota">__SIG_IND__ municípios aparecem em cinza por <b>sigilo
          estatístico</b>: o IBGE suprime o número quando poucas empresas no município
          permitiriam identificá-las. Sigilo não é ausência de indústria.</p>
          <p class="nota">Esta é a camada para ler contra a infraestrutura circular:
          onde há indústria há geração de resíduo em escala e demanda potencial por
          material recuperado.</p>
        </div>__LEGS_RES__
        <p class="dica">Toque num município, ou passe o mouse, para ver de uma vez população,
        IDHM, estágio da cadeia circular e — onde há dado — a massa de resíduo que ele
        gera, para onde ela vai, quanto da população tem coleta seletiva e quanto volta
        como material.__DICA_FONTE__</p>
        <div class="secao">O que o cruzamento mostra</div>
        __BLOCO_CRUZ__
        <p class="nota">O IDHM municipal é de <b>2010</b> — não por escolha de fonte, mas
        porque é o mais recente que existe. Depois do Censo 2010 o índice passou a ser
        calculado com a PNAD Contínua, que só tem representatividade estadual, e a versão
        com o Censo 2022 ainda não foi publicada. A população é a estimativa de 2026, então
        as duas camadas têm defasagem de uma década entre si.</p>
      </div>''' if TEM_CONTEXTO else ''

leg_pop = ''.join(item_legenda(c, t) for c, t in [
    ('#EDF8E9', 'até 1.000 hab.'), ('#BAE4B3', '1.000 a 10.000'),
    ('#74C476', '10.000 a 50.000'), ('#31A354', '50.000 a 300.000'),
    ('#006D2C', 'mais de 300.000'), ('#e0e0e0', 'sem dado')])
leg_dens = ''.join(item_legenda(c, t) for c, t in [
    ('#810F7C', 'mais de 2.500 hab/km²'), ('#8856A7', '400 a 2.500'),
    ('#8C96C6', '80 a 400'), ('#BFD3E6', '20 a 80'),
    ('#F7FCFD', 'menos de 20'), ('#e0e0e0', 'sem dado')])
leg_ind = ''.join(item_legenda(c, t) for c, t in [
    ('#7F0000', 'mais de 150 mil ocupados'), ('#D7301F', '12 mil a 150 mil'),
    ('#FC8D59', '1.600 a 12 mil'), ('#FDD49E', '200 a 1.600'),
    ('#FFF7EC', 'menos de 200'), ('#e0e0e0', 'sob sigilo estatístico')])
leg_idh = ''.join(item_legenda(c, t) for c, t in [
    ('#1B5E20', 'IDHM 0,86 ou mais — muito alto'), ('#8BC34A', '0,80 a 0,86 — alto'),
    ('#F5C518', '0,74 a 0,80 — médio-alto'), ('#E65100', '0,68 a 0,74 — médio'),
    ('#B00020', 'abaixo de 0,68 — baixo'), ('#e0e0e0', 'sem dado')])
def dec(v, casas=2, sinal=False):
    """Decimal com vírgula. Formatado em separado justamente para não encadear
    .replace('.', ',') numa string que também contém prosa."""
    txt = f'{v:+.{casas}f}' if sinal else f'{v:.{casas}f}'
    return txt.replace('.', ',')


bloco_cruz = ''
if TEM_CONTEXTO and cruz:
    r_pop = dec(cruz['r_pop'], 2, sinal=True)
    r_idhm = dec(cruz['r_idhm'], 2, sinal=True)
    r_pop_bruta = dec(cruz['r_pop_bruta'], 2, sinal=True)
    pop0, pop4 = milhar(cruz['pop_med_n0']), milhar(cruz['pop_med_n4'])
    idhm0, idhm4 = dec(cruz['idhm_med_n0'], 3), dec(cruz['idhm_med_n4'], 3)
    bloco_cruz = f'''
    <div class="kpis">
      <div class="kpi"><b>{r_pop}</b><span>correlação com a ordem de grandeza da população</span></div>
      <div class="kpi"><b>{r_idhm}</b><span>correlação com o IDHM</span></div>
    </div>
    <p class="dica">A intuição da reunião era que o vazio circular acompanharia o IDH baixo.
    Acompanha — mas fracamente. O que realmente prevê a presença de infraestrutura é o
    <b>tamanho do município</b>: a população mediana salta de {pop0} habitantes nos
    municípios sem nenhum serviço para {pop4} nos que têm os quatro, enquanto o IDHM médio
    mal se move ({idhm0} contra {idhm4}). O problema é de <b>escala</b>, não de renda.</p>
    <p class="dica">O {r_pop} é medido sobre o <b>logaritmo</b> da população, porque ela é
    assimétrica demais para a correlação direta: metade dos municípios tem menos de 13 mil
    habitantes e a capital tem 11,9 milhões. Sobre o valor cru a correlação cai para
    {r_pop_bruta}, que mede essa assimetria e não a relação. O que separa os municípios não
    é ter 10 mil ou 12 mil habitantes, é ter 10 mil ou 100 mil.</p>'''

# A tese do projeto estava no rodapé da quinta aba, depois de cinco legendas e
# três notas. É a frase que responde ao item 10 do escopo e a que decide política
# pública — sobe para a abertura, resumida, com link para o cruzamento inteiro.
ab_tese = ''
if TEM_CONTEXTO and cruz:
    ab_tese = (
        f'<p class="ab-tese">O que prevê a presença de infraestrutura é o <b>tamanho do '
        f'município</b>, não a renda: a população mediana vai de {milhar(cruz["pop_med_n0"])} '
        f'habitantes nos municípios sem nenhum serviço para {milhar(cruz["pop_med_n4"])} nos '
        f'que têm os quatro, enquanto o IDHM mal se move. '
        f'<a id="ir-cruzamento">Ver o cruzamento →</a></p>')

abertura = f'''
          <div id="abertura">
            <p class="ab-frase">O vazio está <b>dentro</b> das regiões, não entre elas.</p>
            <ul class="ab-nums">
              <li><b>{N_RA_3MAIS} de {N_RA_TOTAL}</b><span>regiões têm pelo menos 3 dos 4
                serviços da cadeia (coleta, reciclagem, tratamento e orgânicos) em algum
                ponto do território</span></li>
              <li><b>{milhar(N_MUN_COMPLETOS)}</b><span>dos {milhar(N_MUN_TOTAL)} municípios
                têm os quatro serviços</span></li>
              <li><b>{milhar(N_MUN_ZERO)}</b><span>não têm nenhum deles</span></li>
            </ul>
            {ab_tese}
            <p class="ab-dica" id="ab-cor"></p>
          </div>'''

# O aviso da escada citava "34,9% dos municípios sem nada" na 9ª Araçatuba, valor
# de uma base anterior: hoje são 10 de 43, ou 23,3%. Número digitado à mão
# envelhece sem avisar, e este envelheceu ao lado do cartão novo. Passa a ser
# interpolado, e a região é a que o próprio dado elege — a de maior vazio entre
# as que a escada promoveria a "Circular".
_CAND = [(ra, mat['classes_ra'][ra]) for ra, n in mat['servicos_por_ra'].items()
         if n == 4 and ra in mat['classes_ra']]
_RA_AVISO, _D_AVISO = max(_CAND, key=lambda x: x[1]['pct_vazio']) if _CAND else (None, None)
_trat_aviso = next((f['properties']['tratamento'] for f in geojson_ra['features']
                    if f['properties']['regiao_administrativa'] == _RA_AVISO), None)
aviso_escada = ('' if not _RA_AVISO else (
    f'No estado, a escada mede <b>presença em algum ponto da região</b> — a {_RA_AVISO} '
    f'aparece como "Circular" tendo <b>'
    + (f'um único</b> estabelecimento de tratamento' if _trat_aviso == 1
       else f'{milhar(_trat_aviso)}</b> estabelecimentos de tratamento')
    + f' e {dec(_D_AVISO["pct_vazio"], 1)}% dos municípios sem nada. '
    f'Para comparar regiões, use a escala de média.'))

# ---------- procedência ----------
# "De quando é esse dado?" é a primeira pergunta de plateia técnica, e o app não
# respondia: a data-base não aparecia em lugar nenhum da interface, e os três
# PDFs — que são servidos pelo MESMO GitHub Pages, ao lado do index.html — não
# tinham link. A data sai do nome do arquivo de cadastro, nunca digitada.
import glob as _glob
import re
_cad = sorted(_glob.glob('cadastro_empresas_*.csv'))
_m = re.search(r'(\d{4})(\d{2})(\d{2})', _cad[-1]) if _cad else None
DATA_BASE = f'{_m.group(3)}/{_m.group(2)}/{_m.group(1)}' if _m else ''
_DOCS = [('guia_de_acesso_mapa_economia_circular.pdf', 'Guia de acesso'),
         ('documento_completo_mapa_economia_circular.pdf', 'Método e fontes'),
         ('analise_estrategica_mapa_economia_circular.pdf', 'Análise estratégica'),
         ('relatorio_entrega_mapa_economia_circular.pdf', 'Relatório de entrega')]
_links = ' · '.join(f'<a href="{a}" target="_blank" rel="noopener">{t}</a>'
                    for a, t in _DOCS if os.path.exists(a))
procedencia = (
    f'<div id="procedencia">Cadastro de CNPJ da Receita Federal'
    + (f', base de <b>{DATA_BASE}</b>' if DATA_BASE else '')
    + '. Também CETESB, SINISA, SINIR, IBGE e ANEEL.'
    + (f'<br>{_links}' if _links else '') + '</div>')

grupo_res = legs_res = ''
if TEM_RESIDUOS:
    grupo_res = """
        <div class="secao">Resíduos e serviço público</div>
        <div class="seg" style="margin-bottom:6px">
          <button data-ctxvar="rsu">Massa de RSU</button>
          <button data-ctxvar="iqr">Qualidade do aterro</button>
        </div>
        <div class="seg" style="margin-bottom:10px">
          <button data-ctxvar="seletiva">Coleta seletiva</button>
          <button data-ctxvar="recuperacao">Recuperação</button>
          <button data-ctxvar="cooperativas">Cooperativas</button>
        </div>"""

    leg_rsu = ''.join(item_legenda(c, t) for c, t in [
        ('#7F2704', 'mais de 3.000 t/dia'), ('#D94801', '300 a 3.000'),
        ('#FD8D3C', '50 a 300'), ('#FDD0A2', '10 a 50'),
        ('#FFF5EB', 'até 10 t/dia'), ('#e0e0e0', 'sem dado')])
    leg_iqr = ''.join(item_legenda(c, t) for c, t in [
        ('#1B5E20', 'IQR 9,5 ou mais — adequado'), ('#8BC34A', '8,5 a 9,5 — adequado'),
        ('#F5C518', '7,0 a 8,5 — limite da adequação'),
        ('#E65100', '5,0 a 7,0 — inadequado'), ('#B00020', 'abaixo de 5,0 — crítico'),
        ('#e0e0e0', 'dispõe fora do estado, sem IQR')])
    leg_sel = ''.join(item_legenda(c, t) for c, t in [
        ('#980043', '100% da população atendida'), ('#DF65B0', '75% a 100%'),
        ('#C994C7', '50% a 75%'), ('#D4B9DA', '25% a 50%'),
        ('#F7F4F9', 'abaixo de 25%'), ('#e0e0e0', 'não respondeu ao SINISA')])
    leg_rec = ''.join(item_legenda(c, t) for c, t in [
        ('#084081', '20% ou mais do coletado'), ('#2B8CBE', '8% a 20%'),
        ('#7BCCC4', '3% a 8%'), ('#CCEBC5', '1% a 3%'),
        ('#F7FCF0', 'abaixo de 1%'), ('#e0e0e0', 'não respondeu ao SINISA')])
    leg_coop = ''.join(item_legenda(c, t) for c, t in [
        ('#00441B', '8 ou mais organizações'), ('#238B45', '4 a 7'),
        ('#74C476', '2 ou 3'), ('#C7E9C0', '1 organização'),
        ('#eeeeee', 'nenhuma cadastrada no SINIR')])
    legs_res = f"""
        <div data-ctxleg="rsu" style="display:none">{leg_rsu}
          <p class="nota">Massa de resíduo sólido urbano gerada por dia, do
          Inventário Estadual da CETESB (edição 2025). A soma dos 645 municípios
          dá 41.017 t/dia, contra 41.083 t/dia declaradas no próprio inventário —
          diferença de 0,16%, de arredondamento.</p>
        </div>
        <div data-ctxleg="iqr" style="display:none">{leg_iqr}
          <p class="nota">IQR — Índice de Qualidade de Aterro de Resíduos, medido
          pela CETESB em fiscalização, não declarado pelo município.
          <b>337 municípios (52,2%) dispõem o resíduo fora do próprio
          território</b>: nesses, a nota é a do aterro que recebe.</p>
        </div>
        <div data-ctxleg="seletiva" style="display:none">{leg_sel}
          <p class="nota">Percentual da população com coleta seletiva, declarado
          ao SINISA (ano-base 2024). 616 dos 645 municípios responderam;
          <b>269 declararam cobertura zero</b>.</p>
        </div>
        <div data-ctxleg="recuperacao" style="display:none">{leg_rec}
          <p class="nota">Quanto do resíduo coletado volta como material —
          recicláveis secos mais orgânicos. A mediana paulista é <b>0,5%</b> e a
          média 2,8%: é o indicador que mostra o tamanho real do desafio.</p>
        </div>
        <div data-ctxleg="cooperativas" style="display:none">{leg_coop}
          <p class="nota">Organizações de catadoras e catadores cadastradas no
          SINIR: 212 em São Paulo, em 110 municípios. Os outros
          <b>535 municípios (82,9%) não têm nenhuma</b> cadastrada.</p>
        </div>"""

painel_contexto = painel_contexto.replace('__DICA_FONTE__', (
    ' As duas primeiras linhas do seletor vêm de cadastro (IBGE, Ipeadata); as de'
    ' resíduos vêm de fiscalização da CETESB e de declaração do município ao SINISA,'
    ' que nem sempre concordam — por isso o popup mostra as duas.'
) if TEM_RESIDUOS else '')

painel_contexto = (painel_contexto.replace('__LEG_POP__', leg_pop)
                   .replace('__LEG_DENS__', leg_dens)
                   .replace('__LEG_IND__', leg_ind)
                   .replace('__ANO_IND__', ANO_IND)
                   .replace('__PO_IND__', milhar(PO_IND))
                   .replace('__UL_IND__', milhar(UL_IND))
                   .replace('__SIG_IND__', str(SIG_IND))
                   .replace('__LEG_IDH__', leg_idh)
                   .replace('__GRUPO_RES__', grupo_res)
                   .replace('__LEGS_RES__', legs_res)
                   .replace('__BLOCO_CRUZ__', bloco_cruz))

HTML = '''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Mapa da Economia Circular — Estado de São Paulo</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script>
<style>__CSS_MAPLIBRE__</style>
<style>__CSS__</style>
</head>
<body>
<div id="app">
  <header id="topo">
    <div id="topo-linha">
      <div id="marca">Mapa da Economia Circular
        <span>Estado de São Paulo · SENAC SP · Revolução Circular</span></div>
    </div>
    <div id="abas-wrap"><nav id="abas">
      <button class="aba ativa" data-tema="hub">Hub Circular
        <span class="aba-sub">Maturidade por região</span></button>
      <button class="aba" data-tema="tratamento">Tratamento de resíduos
        <span class="aba-sub">7 camadas combináveis</span></button>
      <button class="aba" data-tema="biologico">Ciclo biológico
        <span class="aba-sub">Compostagem, biogás e biomassa</span></button>
      <button class="aba" data-tema="reuso">Reuso
        <span class="aba-sub">__N_REUSO__ usados e peças</span></button>__ABA_CTX__
    </nav></div>
  </header>

  <div id="corpo">
    __SIMBOLOS__
    <div id="map"></div>
    <div id="aviso-basemap">
      <b>Mapa de base indisponível aqui.</b> Este ambiente bloqueia requisições a
      outros domínios, então o fundo cartográfico (ruas, rótulos de cidade, estados
      vizinhos) não carregou. Os limites de município e de região, os pontos e todos
      os dados são desta própria página e continuam completos.
    </div>
    <div id="norte" title="Norte geográfico">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 2 L15.4 13 L12 10.8 L8.6 13 Z" fill="#1B5E20"/>
        <path d="M12 22 L8.6 13 L12 15.2 L15.4 13 Z" fill="#c9c9c9"/>
      </svg>
      <span>N</span>
    </div>
    <button id="ver-estado" title="Voltar à vista do estado inteiro">Estado<br>inteiro</button>
    <div id="minimapa">
      <svg viewBox="0 0 __MINI_W__ __MINI_H__" aria-hidden="true">
        <path id="mini-fundo" d="" fill="#E4EBE3" stroke="#A9BDA6" stroke-width="0.7"
              stroke-linejoin="round"/>
        <path id="mini-destaque" d="" fill="#8BC34A" stroke="#1B5E20" stroke-width="0.9"
              stroke-linejoin="round"/>
        <rect id="mini-vista" x="0" y="0" width="0" height="0" fill="rgba(27,94,32,0.14)"
              stroke="#1B5E20" stroke-width="1.2" vector-effect="non-scaling-stroke"/>
      </svg>
      <div id="mini-rotulo"></div>
    </div>
    <aside id="painel">
      <div id="painel-topo">
        <div id="painel-titulo">Hub Circular</div>
        <button id="recolher" title="Recolher painel">✕</button>
      </div>
      <div id="painel-corpo">

        <!-- ---------- HUB ---------- -->
        <div class="painel-tema" data-tema="hub">
          <button id="voltar">← Voltar</button>
          <div id="trilha"></div>
          __ABERTURA__
          <div class="seg" style="margin-bottom:11px">
            <button data-corhub="classe" class="on">Escala 0-4</button>
            <button data-corhub="estagio">Estágio da cadeia</button>
          </div>
          <div class="secao" id="titulo-escala">Maturidade da região</div>
          <div id="leg-classe">__LEG_CLASSE__</div>
          <div id="leg-nivel" style="display:none">__LEG_NIVEL__</div>
          <div id="leg-estagio" style="display:none">__LEG_ESTAGIO__</div>
          <p class="nota" id="aviso-escada" style="display:none">__AVISO_ESCADA__</p>
          <div id="leg-hachura">
            <div class="secao">Cobertura (hachura)</div>
            <div class="leg-item"><span class="sw hach-liso"></span>
              <span class="leg-txt">Menos de 15% dos municípios sem registro</span></div>
            <div class="leg-item"><span class="sw hach-leve"></span>
              <span class="leg-txt">15% a 30% sem registro</span></div>
            <div class="leg-item"><span class="sw hach-forte"></span>
              <span class="leg-txt">30% ou mais sem registro</span></div>
          </div>
          <div id="leg-pins" style="display:none">
            <div class="secao">Atividade dos pontos</div>
            __LEG_PINS__
          </div>
          <div id="hub-vazio" style="display:none"></div>
          <p class="dica">Clique numa região para ver os municípios; clique num município
          para ver as empresas.</p>
          __BLOCO_VAZIO__
          <!-- A ressalva de geocodificação continua inteira, e continua sendo a
               primeira coisa que alguém auditando o mapa encontra — mas deixou de
               ocupar o espaço nobre da abertura. O resumo honesto fica no summary,
               visível sem abrir. -->
          <details id="qualidade">
            <summary>__RESUMO_QUALIDADE__</summary>
            <div id="bloco-sem-coord" style="display:none">
              <a href="#" id="link-sem-coord"></a>
              <div id="corpo-sem-coord" style="display:none"></div>
              <button id="ver-mais" style="display:none">Ver mais</button>
            </div>
            <p class="nota">__NOTA_VIES__</p>
          </details>
        </div>

        <!-- ---------- TRATAMENTO ---------- -->
        <div class="painel-tema" data-tema="tratamento" style="display:none">
          <div class="filtro-linha">
            <select class="ctrl filtro-ra"><option value="">Todas as regiões</option>__OPCOES_RA__</select>
          </div>
          <div class="seg" style="margin-bottom:4px">
            <button data-modo="pontos" class="on">Pontos</button>
            <button data-modo="calor">Densidade</button>
          </div>
          <div class="kpis" id="contagem"></div>
          <div class="secao">Colorir por</div>
          <!-- era um segmento de 2 botões; com 4 opções eles não cabem na lateral,
               e um select cresce sem quebrar o layout -->
          <select class="ctrl" id="cor-trat" style="margin-bottom:4px">
            <option value="camada" selected>Camada da cadeia</option>
            <option value="circular">Categoria circular (ISO 59000)</option>
            <option value="tipo">Tipo de organização</option>
            <option value="porte">Porte da empresa</option>
          </select>
          <div id="leg-circular" style="display:none">
            <div class="secao">Categoria circular (ISO 59000)</div>
            __LEG_CIRCULAR__
            <p class="nota">As seis categorias da ISO 59000 têm CNAE próprio na Receita
            Federal. Versões anteriores deste mapa afirmavam o contrário para reuso,
            remanufatura e logística reversa: era um recorte de 10 CNAEs que cobria só a
            cadeia de resíduo sólido, não uma ausência da fonte.</p>
          </div>
          <div id="leg-tipo" style="display:none">
            <div class="secao">Tipo de organização</div>
            __LEG_TIPO__
            <p class="nota">Derivado da natureza jurídica. <b>99,5% são empresas
            privadas</b> e 92,7% são microempresas — a economia circular formal de São
            Paulo é micro e privada, não uma rede de cooperativas ou de programas
            públicos. As __N_COOP__ cooperativas, forma jurídica da maioria das
            organizações de catadores, estão destacadas em rosa.</p>
            <p class="nota">Academia não aparece: universidade não se cadastra com CNAE
            de resíduo nem de reparo. Mapeá-la exige outra fonte, como o Diretório de
            Grupos de Pesquisa do CNPq.</p>
          </div>
          <div id="leg-porte" style="display:none">
            <div class="secao">Porte da empresa</div>
            __LEG_PORTE__
            <p class="nota">Porte é o dado oficial do cadastro. O escopo pedia
            "piloto / regional / estadual", que é alcance de iniciativa — isso o cadastro
            não tem, e microempresa não é sinônimo de piloto.</p>
          </div>
          <div id="bloco-camadas">
          <div class="secao">Camadas (combináveis)</div>
          __CHK_CAMADAS__
          <div class="secao">Material recuperado</div>
          <div id="sub-materiais" class="sub-bloco">
            __CHK_MATERIAIS__
            <p class="nota">Só metal e plástico têm CNAE próprio na Receita Federal.
            Papel, vidro e construção civil caem todos no código genérico 3839-4/99 e
            não podem ser separados por esta fonte.</p>
          </div>
          </div>
        </div>

        <!-- ---------- CICLO BIOLÓGICO ---------- -->
        <div class="painel-tema" data-tema="biologico" style="display:none">
          <div class="filtro-linha">
            <select class="ctrl filtro-ra"><option value="">Todas as regiões</option>__OPCOES_RA__</select>
          </div>
          <div class="seg" style="margin-bottom:4px">
            <button data-modo="pontos" class="on">Pontos</button>
            <button data-modo="calor">Densidade</button>
          </div>
          <div class="kpis" id="contagem-bio"></div>
          <div class="secao">Fontes</div>
          __CHK_CICLOS__
          <p class="dica">O tamanho do círculo é proporcional à potência outorgada.
          O estado soma __MW_TOTAL__ MW em operação — a esmagadora maioria de bagaço
          de cana, no cinturão canavieiro do interior.</p>
        </div>

        <!-- ---------- REUSO E REPARO ---------- -->
        <div class="painel-tema" data-tema="reuso" style="display:none">
          <div class="filtro-linha">
            <select class="ctrl filtro-ra"><option value="">Todas as regiões</option>__OPCOES_RA__</select>
          </div>
          <div class="seg" style="margin-bottom:4px">
            <button data-modo="pontos" class="on">Pontos</button>
            <button data-modo="calor">Densidade</button>
          </div>
          <div class="kpis" id="contagem-reuso"></div>
          <div id="carregando-reuso" class="nota" style="display:none">
            Baixando os pontos de reuso…</div>
          <div class="secao">Atividade (combinável)</div>
          __CHK_REUSO__
          <p class="dica">Recolocar um produto em circulação é a estratégia
          <b>Reuso</b>, uma das seis categorias que o escopo pede. São __N_REUSO__
          estabelecimentos de comércio de usados e de peças recuperadas, em tema
          separado porque, ligados junto com o resto, competiriam visualmente com a
          infraestrutura de resíduo.</p>
          <p class="nota">Não entram no índice de maturidade, que mede especificamente a
          cadeia de resíduo sólido. Um ferro-velho é economia circular, mas não é
          infraestrutura de coleta ou reciclagem.</p>
          <p class="nota">Esta camada já teve 58.647 pontos: incluía a divisão 95
          (reparação de objetos pessoais e domésticos), que saiu em 29/11/2026 por
          decisão de escopo — eram 44.436 estabelecimentos, 75,8% da camada. O escopo
          do cliente pede "reuso" e não menciona reparo. Tecnicamente reparar é R4 no
          esquema dos 9R, então a exclusão é de escopo, não de dado, e está registrada
          no código. Fica de fora também o CNAE 9511-8/00 (reparação de computadores),
          por motivo diferente: dos 55.913 estabelecimentos, a amostra mostrou
          predomínio de prestador de serviço de TI.</p>
        </div>
        __PAINEL_CTX__
        __PROCEDENCIA__

      </div>
    </aside>
  </div>
</div>
<script>__JS__</script>
</body>
</html>'''

js = (JS
      .replace('__RA__', json.dumps(geojson_ra, ensure_ascii=False))
      .replace('__MUN__', json.dumps(geojson_mun, ensure_ascii=False))
      .replace('__PONTOS__', json.dumps(compacta(D['pontos']), ensure_ascii=False))
      .replace('__COOPS__', json.dumps(geojson_coops, ensure_ascii=False))
      .replace('__MATCH_CLASSE__', json.dumps(match_classe))
      .replace('__MATCH_ESTAGIO__', json.dumps(match_estagio))
      .replace('__MATCH_CAMADA__', json.dumps(match_camada))
      .replace('__MATCH_MATERIAL__', json.dumps(match_material))
      .replace('__MATCH_CICLO__', json.dumps(match_ciclo))
      .replace('__MATCH_CIRCULAR__', json.dumps(match_circular))
      .replace('__MATCH_REUSO__', json.dumps(match_reuso))
      .replace('__MATCH_TIPO__', json.dumps(match_tipo))
      .replace('__MATCH_PORTE__', json.dumps(match_porte))
      .replace('__N_CAMADAS__', str(len(CAMADAS)))
      .replace('__CNAE_DESC__', json.dumps(CNAE_DESC, ensure_ascii=False))
      .replace('__COR_TIPO__', json.dumps(COR_TIPO, ensure_ascii=False))
      .replace('__SEM_COORD__', json.dumps(D['sem_coordenada'], ensure_ascii=False))
      .replace('__MINI_W__', str(MINI_W)).replace('__MINI_H__', str(MINI_H))
      .replace('__MINIS__', json.dumps(MINIS, ensure_ascii=False))
      .replace('__PALETA__', json.dumps(PALETA))
      .replace('__ESTAGIOS__', json.dumps(ESTAGIOS))
      .replace('__ESTAGIO_NOMES__', json.dumps([ESTAGIO_INFO[e][0] for e in ESTAGIOS],
                                               ensure_ascii=False))
      .replace('__RESUMO_QUALIDADE_JS__', json.dumps(resumo_qualidade, ensure_ascii=False))
      .replace('__TEM_CONTEXTO__', 'true' if TEM_CONTEXTO else 'false'))

html = (HTML
        .replace('__CSS_MAPLIBRE__', open(CSS_MAPLIBRE, encoding='utf-8').read())
        .replace('__SIMBOLOS__', simbolos())
        .replace('__CSS__', CSS)
        .replace('__ABA_CTX__', aba_contexto)
        .replace('__PAINEL_CTX__', painel_contexto)
        .replace('__ABERTURA__', abertura)
        .replace('__RESUMO_QUALIDADE__', resumo_qualidade)
        .replace('__AVISO_ESCADA__', aviso_escada)
        .replace('__PROCEDENCIA__', procedencia)
        .replace('__LEG_CLASSE__', leg_classe)
        .replace('__LEG_NIVEL__', leg_nivel)
        .replace('__LEG_ESTAGIO__', leg_estagio)
        .replace('__LEG_PINS__', leg_pins)
        .replace('__MINI_W__', str(MINI_W)).replace('__MINI_H__', str(MINI_H))
        .replace('__LEG_CIRCULAR__', leg_circular)
        .replace('__LEG_TIPO__', leg_tipo)
        .replace('__LEG_PORTE__', leg_porte)
        .replace('__CHK_REUSO__', chk_reuso)
        .replace('__N_REUSO__', milhar(N_REUSO))
        .replace('__N_COOP__', milhar(N_COOP))
        .replace('__BLOCO_VAZIO__', bloco_vazio)
        .replace('__NOTA_VIES__', nota_vies)
        .replace('__CHK_CAMADAS__', chk_camadas)
        .replace('__CHK_MATERIAIS__', chk_materiais)
        .replace('__CHK_CICLOS__', chk_ciclos)
        .replace('__OPCOES_RA__', opcoes_ra)
        .replace('__MW_TOTAL__', str(mw_total).replace('.', ','))
        .replace('__JS__', js))

with open(SAIDA, 'w', encoding='utf-8') as f:
    f.write(html)
print(f'-> {SAIDA} ({round(os.path.getsize(SAIDA)/1024/1024, 2)} MB)')

# Os pontos de reuso vão num arquivo ao lado, baixado só quando o tema é aberto.
# Precisa ser publicado JUNTO com o index.html, na mesma pasta — sem ele o tema
# Reuso abre vazio e mostra o aviso de arquivo ausente.
with open(SAIDA_REUSO, 'w', encoding='utf-8') as f:
    json.dump(compacta(D['pontos_reuso']), f, ensure_ascii=False)
print(f'-> {SAIDA_REUSO} ({round(os.path.getsize(SAIDA_REUSO)/1024/1024, 2)} MB, '
      f'{N_REUSO} pontos de reuso, carregados sob demanda)')
if N_REUSO == 0:
    print('   AVISO: nenhum ponto de reuso. A base de ampliação foi enriquecida? '
          '(geocodifica_cep.py -> enriquece.py)')
