#!/usr/bin/env python3
"""Gera o documento completo do projeto: processo, dados, método, insights, conclusões e lacunas."""
import duckdb
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, HRFlowable, PageBreak)

from maturidade import apura, NIVEL_INFO, CLASSE_INFO, ESTAGIO_INFO, ESTAGIOS
from dados_app import (CAMADAS, MATERIAIS, CICLOS, CIRCULARES,
                       carrega as carrega_app)
from cnaes_circulares import TODOS as CNAES_DO_MAPA
import ampliacao_numeros as AMP
import cadastro_numeros as CAD

SAIDA = 'documento_completo_mapa_economia_circular.pdf'
DATA_DOC = '29/11/2026'

VERDE = colors.HexColor('#1B5E20')
VERDE_MED = colors.HexColor('#2E7D32')
VERDE_CLARO = colors.HexColor('#E8F5E9')
VERMELHO_CLARO = colors.HexColor('#FFEBEE')
AMBAR_CLARO = colors.HexColor('#FFF8E1')
CINZA = colors.HexColor('#555555')
CINZA_CLARO = colors.HexColor('#F5F5F5')

CNAE_DESC = {
    '3811400': 'Coleta de resíduos não-perigosos',
    '3812200': 'Coleta de resíduos perigosos',
    '3821100': 'Tratamento/disposição não-perigosos',
    '3822000': 'Tratamento/disposição perigosos',
    '3831901': 'Recuperação de sucata de alumínio',
    '3831999': 'Recuperação de sucata metálica',
    '3832700': 'Recuperação de materiais plásticos',
    '3839401': 'Usinas de compostagem',
    '3839499': 'Recuperação de materiais (outros)',
    '3900500': 'Descontaminação',
}

con = duckdb.connect()
t_res = "read_csv('empresas_sp_circular_enriquecido.csv', header=true, all_varchar=true)"
t_en = "read_csv('energia_biomassa_biogas_enriquecido.csv', header=true, all_varchar=true)"
# A ampliação de 21/11/2026 (reuso, logística reversa e remanufatura) também é
# categoria circular e precisa entrar na contagem por categoria. Enquanto não
# entrava, a tabela imprimia ZERO para essas três — e o texto em volta usava o
# zero como achado, dizendo que elas "não existem no cadastro". Têm CNAE próprio
# e somam dezenas de milhares de estabelecimentos; ver ampliacao_numeros.py.
#
# O FILTRO POR CNAE É OBRIGATÓRIO (acrescentado em 29/11/2026). O CSV é a
# extração de 21/11 e continua trazendo os CNAEs que saíram do recorte depois
# dela: reparação de bicicletas em 26/11 e a divisão 95 inteira em 29/11. Lido
# cru, ele dava 58.647 de Reuso — o tamanho da camada ANTIGA — enquanto o app
# publicado mostrava 14.211. É a mesma divergência que ampliacao_numeros.py
# existe para impedir, e aqui ela entrava por outra porta. Quem manda no recorte
# é cnaes_circulares.TODOS; o CSV é só o estoque.
_IN_CNAES = ', '.join(f"'{c}'" for c in sorted(CNAES_DO_MAPA))
t_amp = ("(SELECT * FROM read_csv('empresas_sp_ampliacao_enriquecido.csv', header=true, "
         f"all_varchar=true) WHERE cnae_principal IN ({_IN_CNAES}))")

total_base = con.sql(f"SELECT count(*) FROM {t_res}").fetchone()[0]
total_geo = con.sql(f"SELECT count(*) FROM {t_res} WHERE latitude != ''").fetchone()[0]
total_energia = con.sql(f"SELECT count(*) FROM {t_en}").fetchone()[0]
total_mapa = total_geo + total_energia

# Denominador da tabela de CATEGORIA CIRCULAR. total_mapa cobre só resíduos +
# energia; a contagem por categoria inclui a ampliação desde 27/11/2026, então
# usar total_mapa ali faria as sete linhas somarem muito mais de 100%.
total_ampliacao = con.sql(f"SELECT count(*) FROM {t_amp} WHERE latitude != ''").fetchone()[0]
total_circular = total_mapa + total_ampliacao

status_geo = dict(con.sql(f"SELECT geocode_status, count(*) FROM {t_res} GROUP BY 1").fetchall())
por_cnae = dict(con.sql(f"SELECT cnae_principal, count(*) FROM {t_res} GROUP BY 1").fetchall())
por_categoria = dict(con.sql(f"""
    WITH u AS (SELECT categoria_circular FROM {t_res} WHERE latitude != ''
               UNION ALL SELECT categoria_circular FROM {t_en}
               UNION ALL SELECT categoria_circular FROM {t_amp} WHERE latitude != '')
    SELECT categoria_circular, count(*) FROM u GROUP BY 1
""").fetchall())

# As categorias da ISO 59000 e quantas delas a base alcança DE FATO, apuradas.
# A lista vem de dados_app.CIRCULARES — a mesma que pinta a legenda do app —
# menos o balde não-circular de tratamento/disposição, para não existirem duas
# listas de categoria podendo discordar.
#
# Até 30/11/2026 a seção 3 afirmava "das 6 categorias da ISO 59000, a base
# alcança 3", escrito à mão, enquanto a tabela da seção 6.4 — que lê
# por_categoria — já listava as seis com contagem. O documento contradizia a si
# mesmo. A frase agora conta.
BALDE_NAO_CIRCULAR = 'Tratamento/disposição'
ISO_CATEGORIAS = [c for c in CIRCULARES if c != BALDE_NAO_CIRCULAR]
ISO_NA_BASE = [c for c in sorted(ISO_CATEGORIAS, key=lambda c: -por_categoria.get(c, 0))
               if por_categoria.get(c, 0)]
mw_biomassa = str(con.sql(f"SELECT round(sum(CAST(potencia_outorgada_kw AS DOUBLE))/1000,1) FROM {t_en} WHERE categoria_energia='Biomassa'").fetchone()[0]).replace('.', ',')
mw_biogas = str(con.sql(f"SELECT round(sum(CAST(potencia_outorgada_kw AS DOUBLE))/1000,1) FROM {t_en} WHERE categoria_energia='Biogás'").fetchone()[0]).replace('.', ',')

por_ra = con.sql("""
    WITH n_mun AS (
      SELECT regiao_administrativa, count(*) qtd FROM read_csv('municipios_regiao_administrativa.csv', header=true) GROUP BY 1
    ), n_ini AS (
      SELECT regiao_administrativa, count(*) n FROM (
        SELECT regiao_administrativa FROM read_csv('empresas_sp_circular_enriquecido.csv', header=true, all_varchar=true) WHERE latitude!='' AND regiao_administrativa!=''
        UNION ALL SELECT regiao_administrativa FROM read_csv('energia_biomassa_biogas_enriquecido.csv', header=true, all_varchar=true) WHERE regiao_administrativa!=''
      ) GROUP BY 1
    )
    SELECT i.regiao_administrativa, i.n, m.qtd, round(i.n*1.0/m.qtd,1) norm,
           i.n*1.0/m.qtd cheio
    -- ORDER BY pelo valor ARREDONDADO embaralha linhas que empatam depois do
    -- arredondamento (Aracatuba 6,3721 e Pres. Prudente 6,3962 viram 6,4 as duas;
    -- Ribeirao Preto 20,96 e SJ Campos 21,00 viram 21,0). Ordena pelo valor cheio;
    -- o arredondado serve so para exibir.
    FROM n_ini i JOIN n_mun m USING(regiao_administrativa) ORDER BY cheio
""").fetchall()

# formata numeros isoladamente (nunca encadear .replace em string com prosa)
def fmt(n):
    return f'{n:,}'.replace(',', '.')


def num(v, casas=1):
    """Formata numero com virgula decimal SEM tocar na pontuacao do texto ao redor.

    Decimal com PONTO num documento em portugues e erro de formatacao; e sempre
    tentador encadear .replace('.', ',') na frase inteira, mas isso tambem troca
    o ponto final e o separador de milhar (ja aconteceu duas vezes neste arquivo).
    Formate o numero aqui, isolado, e monte a frase depois.
    """
    return f'{v:.{casas}f}'.replace('.', ',')


def lista_pt(itens):
    """Enumera em português: "a, b e c" — sem vírgula antes do "e"."""
    itens = list(itens)
    if len(itens) <= 1:
        return itens[0] if itens else ''
    return ', '.join(itens[:-1]) + ' e ' + itens[-1]


total_base_fmt, total_geo_fmt, total_mapa_fmt = fmt(total_base), fmt(total_geo), fmt(total_mapa)
pct_geo = num(100*total_geo/total_base) + '%'
pct_falhou = num(100*status_geo.get("falhou",0)/total_base, 2) + '%'
# cobertura territorial calculada, não fixa: ficou desatualizada quando a
# geocodificação por CEP colocou mais 26 municípios no mapa
from enriquece import chave as _chave
_malha_cob = {f['properties']['municipio_norm'] for f in apura(con)['geojson_mun']['features']}
_com_ponto = set()
for _tab, _filtro in ((t_res, "latitude != ''"), (t_en, '1=1')):
    for (_mun,) in con.sql(f'SELECT DISTINCT municipio FROM {_tab} WHERE {_filtro}').fetchall():
        _com_ponto.add(_chave(_mun))
_com_ponto &= _malha_cob
N_MUN_TOTAL = len(_malha_cob)
N_COBERTOS = len(_com_ponto)
N_SEM_COB = N_MUN_TOTAL - N_COBERTOS
pct_cobertura = f'{100 * N_COBERTOS / N_MUN_TOTAL:.1f}%'.replace('.', ',')

# indice de maturidade: vem do MESMO modulo que gera o mapa, para o documento nunca
# divergir do que esta publicado
mat = apura(con)
dist_mun = mat['dist_municipal']
n_mun_total = mat['total_municipios']
media_estadual = f"{mat['media_estadual']:.2f}".replace('.', ',')
classes_ra = mat['classes_ra']
ras_por_classe = {}
for _nome, _c in classes_ra.items():
    ras_por_classe.setdefault(_c['classe'], []).append(_nome)
ras_por_hachura = {}
for _nome, _c in classes_ra.items():
    ras_por_hachura.setdefault(_c['listras'], []).append(_nome)
dist_estagio = mat['dist_estagio']
APP = carrega_app(con)
conta_camada, conta_material = APP['conta_camada'], APP['conta_material']
conta_ciclo, mw_ciclo = APP['conta_ciclo'], APP['mw_ciclo']

# cruzamento maturidade x contexto socioeconômico
import collections as _collections_doc
import csv as _csv, math as _math, statistics as _st
_ctx = {r['cod_ibge']: r for r in _csv.DictReader(open('contexto_municipios.csv', encoding='utf-8'))}
_l = []
for _f in mat['geojson_mun']['features']:
    _c = _ctx.get(_f['properties']['codarea'])
    if _c and _c['idhm'] and _c['populacao']:
        _l.append((float(_c['idhm']), int(_c['populacao']), _f['properties']['nivel']))


def _pearson(xs, ys):
    mx, my = _st.mean(xs), _st.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5
    return num / den if den else 0.0


R_IDHM = _pearson([x[0] for x in _l], [x[2] for x in _l])
R_POP = _pearson([_math.log10(max(x[1], 1)) for x in _l], [x[2] for x in _l])
# a correlacao publicada e com o LOG da populacao; sobre o valor bruto da 0,17, e
# apresentar 0,69 como "correlacao com a populacao" sem dizer isso engana.
R_POP_BRUTA = _pearson([x[1] for x in _l], [x[2] for x in _l])
POP_N0 = int(_st.median([x[1] for x in _l if x[2] == 0]))
POP_N4 = int(_st.median([x[1] for x in _l if x[2] == 4]))
IDHM_N0 = _st.mean([x[0] for x in _l if x[2] == 0])
IDHM_N4 = _st.mean([x[0] for x in _l if x[2] == 4])

# Apurados do resultado. A versao anterior tinha esses numeros escritos a mao na
# prosa; quando a base do CNPJ foi atualizada (jun -> set/2026) todos mudaram, e
# texto fixo mente em silencio. Qualquer numero citado abaixo sai daqui.
from stats_geocodificacao import apura as _apura_geo
from maturidade import calcula_nivel as _niv, estagio as _est
GEO = _apura_geo()

_MAPA_EST = {'sem': 0, 'incipiente': 1, 'basico': 2, 'estruturado': 3, 'circular': 4}
_props = [f['properties'] for f in mat['geojson_mun']['features']]

# discordancia entre a contagem (0-4) e a escada nomeada, municipio a municipio
_disc = [(p['nivel'], p['estagio']) for p in _props
         if _MAPA_EST[p['estagio']] != p['nivel']]
DISC_TOTAL = len(_disc)
DISC_3_PARA_BASICO = sum(1 for n, e in _disc if n == 3 and e == 'basico')
DISC_2_PARA_INCIP = sum(1 for n, e in _disc if n == 2 and e == 'incipiente')
DISC_OUTROS = DISC_TOTAL - DISC_3_PARA_BASICO - DISC_2_PARA_INCIP
# o rebaixamento a "incipiente" nao e so por falta de coleta: metade e por falta
# de reciclagem. Contagens exclusivas, para somarem exatamente DISC_2_PARA_INCIP.
_r2 = [p for p in _props if p['nivel'] == 2 and p['estagio'] == 'incipiente']
DISC_SEM_AMBOS = sum(1 for p in _r2 if not (p.get('coleta') or 0) and not (p.get('reciclagem') or 0))
DISC_SO_SEM_COLETA = sum(1 for p in _r2 if not (p.get('coleta') or 0)) - DISC_SEM_AMBOS
DISC_SO_SEM_RECIC = sum(1 for p in _r2 if not (p.get('reciclagem') or 0)) - DISC_SEM_AMBOS

# regra ANTIGA (presenca do servico em algum ponto da RA), para o contraste
_agg = {}
for p in _props:
    v = _agg.setdefault(p['regiao_administrativa'], [0, 0, 0, 0])
    for _i, _k in enumerate(('coleta', 'reciclagem', 'tratamento', 'organicos')):
        v[_i] += p.get(_k) or 0
RA_NIVEL_MAX_REGRA_ANTIGA = sum(1 for v in _agg.values() if _niv(*v) == 4)
RA_CIRCULAR_PELA_ESCADA = sum(1 for v in _agg.values() if _est(*v) == 'circular')
RA_TOTAL = len(_agg)

_ara = mat['classes_ra'].get('9ª Araçatuba', {})
PCT_VAZIO_ARACATUBA = f"{_ara.get('pct_vazio', 0):.1f}%".replace('.', ',')
TRAT_ARACATUBA = _agg.get('9ª Araçatuba', [0, 0, 0, 0])[2]
_sjrp = mat['classes_ra'].get('8ª São José do Rio Preto', {})
PCT_VAZIO_SJRP = f"{_sjrp.get('pct_vazio', 0):.1f}%".replace('.', ',')

# municipios que ficariam sem ponto no mapa se so a 1a passada existisse
_P1 = {'endereco_estruturado', 'endereco_livre', 'cep_aproximado'}
_linhas_geo = list(_csv.DictReader(open('empresas_sp_circular_enriquecido.csv',
                                            encoding='utf-8')))
_mun_todos = {_chave(r['municipio']) for r in _linhas_geo}
_mun_p1 = {_chave(r['municipio']) for r in _linhas_geo if r['geocode_status'] in _P1}
MUN_SEM_PIN_APOS_P1 = len(_mun_todos - _mun_p1)

# pior taxa de falha POR RA depois das duas passadas
_ra_final = {}
for r in _linhas_geo:
    _k = r.get('regiao_administrativa') or '(sem RA)'
    _d = _ra_final.setdefault(_k, [0, 0])
    _d[0] += 1
    if not r['latitude']:
        _d[1] += 1
_pior_final = max((d[1] / d[0] for d in _ra_final.values()), default=0)
PIOR_FALHA_FINAL = f'{100 * _pior_final:.2f}%'.replace('.', ',')

# Contrafactual do bug corrigido na v7 (indice filtrado por coordenada). CUIDADO:
# "645 - municipios com estabelecimento geocodificado" NAO e esse contrafactual —
# ignora as usinas da ANEEL, que contam como "organicos" em 10 municipios sem
# nenhum CNPJ de residuo, e da 74 por outro motivo. O contrafactual certo soma as
# usinas dos dois lados e muda so o filtro de coordenada.
_mun_usina = {_chave(_r['municipio']) for _r in
              _csv.DictReader(open('energia_biomassa_biogas_enriquecido.csv', encoding='utf-8'))}
_malha_mun = {f['properties']['municipio_norm'] for f in mat['geojson_mun']['features']}
_com_coord = {_chave(r['municipio']) for r in _linhas_geo if r['latitude']}
MUN_SEM_REGISTRO_SO_COM_COORD = n_mun_total - len((_com_coord | _mun_usina) & _malha_mun)

# fatia da Grande SP e as 3 RAs que concentram as usinas — apurados, nao escritos a mao
_tot_ini = sum(r[1] for r in por_ra)
PCT_GSP_DOC = f'{100 * max(r[1] for r in por_ra) / _tot_ini:.1f}'.replace('.', ',')
_us = con.sql(f"""SELECT regiao_administrativa, count(*) n FROM {t_en}
                 WHERE regiao_administrativa!='' GROUP BY 1 ORDER BY n DESC LIMIT 3""").fetchall()
TOP3_ENERGIA = ', '.join(r[0].split(' ', 1)[-1] for r in _us)

# Contagem por ELEMENTO do indice de maturidade. Nao use conta_camada aqui: a camada
# 'tratamento' do app exclui descontaminacao (3900-5/00), que o indice INCLUI em
# tratamento_disposicao. Isso fazia o documento dizer 260 onde o README dizia 326,
# para a mesma frase ("o elo escasso do estado"). Alem disso conta_camada so conta
# ponto no mapa; aqui o universo e a base inteira, como no indice.
from maturidade import ELEMENTOS as _ELEM
_por_cnae = {c: e for e, cs in _ELEM.items() for c in cs}
_conta_elem = {}
for _r in _linhas_geo:
    _e = _por_cnae.get(_r['cnae_principal'])
    if _e:
        _conta_elem[_e] = _conta_elem.get(_e, 0) + 1

# IDHM medio por RA — o superlativo "a regiao mais pobre" estava atribuido a Registro,
# mas o menor IDHM medio do estado e o da 16a Itapeva.
_idhm_ra = {}
for _p in _props:
    _c = _ctx.get(str(_p['codarea']))
    if not _c:
        continue
    try:
        _idhm_ra.setdefault(_p['regiao_administrativa'], []).append(float(_c['idhm']))
    except (ValueError, KeyError):
        pass
_ord_idhm = sorted(((_ra, sum(_v) / len(_v)) for _ra, _v in _idhm_ra.items()), key=lambda x: x[1])
IDHM_ITAPEVA = f"{dict(_ord_idhm)['16ª Itapeva']:.3f}".replace('.', ',')
IDHM_REGISTRO = f"{dict(_ord_idhm)['2Aª Registro']:.3f}".replace('.', ',')
IDHM_3A_MENOR = f'{_ord_idhm[2][1]:.3f}'.replace('.', ',')

# A frase que introduz esta tabela fala da falha da 1a PASSADA; mat[...] traz a
# falha FINAL (depois das duas passadas), que e quase zero. Fontes diferentes para
# a mesma grandeza anunciada — usar a da 1a passada, que e o que o texto discute.
# volume da falha da 1a passada: a TAXA e maior no interior, mas o VOLUME e
# metropolitano — a frase antiga ("cidades pequenas do interior") so via a taxa.
_P1_SET = {'endereco_estruturado', 'endereco_livre', 'cep_aproximado'}
_falhou_p1 = [_r for _r in _linhas_geo if _r['geocode_status'] not in _P1_SET]
FALHA_GSP = sum(1 for _r in _falhou_p1 if _r.get('regiao_administrativa') == '1ª Grande SP')
FALHA_CAPITAL = sum(1 for _r in _falhou_p1 if _chave(_r['municipio']) == _chave('SAO PAULO'))

FALHA_RA = [(_ra, {'total': _d['total'], 'sem_coord': _d['sem_coord'], 'pct': _d['pct']})
            for _ra, _d in GEO['falha_ra_primeira']]
N_ZEROS_FALSOS = len(mat['municipios_sem_pin'])
TOTAL_SEM_COORD = mat['total_sem_coord']

mun_sem_registro = dist_mun[0]
pct_sem_registro = num(100*mun_sem_registro/n_mun_total) + '%'


ss = getSampleStyleSheet()
h1 = ParagraphStyle('h1', parent=ss['Heading1'], textColor=VERDE, fontSize=15, spaceBefore=18, spaceAfter=7)
h2 = ParagraphStyle('h2', parent=ss['Heading2'], textColor=VERDE_MED, fontSize=11.5, spaceBefore=10, spaceAfter=4)
titulo = ParagraphStyle('titulo', parent=ss['Title'], textColor=VERDE, fontSize=21, leading=26)
sub = ParagraphStyle('sub', parent=ss['Normal'], textColor=CINZA, fontSize=11, spaceAfter=2)
corpo = ParagraphStyle('corpo', parent=ss['Normal'], fontSize=10.5, leading=15.5, spaceAfter=7)
item = ParagraphStyle('item', parent=corpo, leftIndent=12, spaceAfter=4)
cel = ParagraphStyle('cel', parent=ss['Normal'], fontSize=9.3, leading=12)
cel_b = ParagraphStyle('cel_b', parent=cel, textColor=colors.white, fontName='Helvetica-Bold')
cel_feito = ParagraphStyle('cel_feito', parent=cel, textColor=VERDE_MED, fontName='Helvetica-Bold')
cel_parcial = ParagraphStyle('cel_parcial', parent=cel, textColor=colors.HexColor('#B26A00'), fontName='Helvetica-Bold')
cel_naofeito = ParagraphStyle('cel_naofeito', parent=cel, textColor=colors.HexColor('#C62828'), fontName='Helvetica-Bold')
rodape = ParagraphStyle('rodape', parent=ss['Normal'], fontSize=8, textColor=CINZA, alignment=1)
resumo_box = ParagraphStyle('resumo', parent=corpo, backColor=VERDE_CLARO, borderPadding=10, leading=16)

story = []
def P(txt, st=corpo): story.append(Paragraph(txt, st))
def SP_(h=8): story.append(Spacer(1, h))
def linha(cor=colors.HexColor('#CCCCCC')): story.append(HRFlowable(width='100%', thickness=0.6, color=cor, spaceAfter=8))

# ============ CAPA / SUMARIO EXECUTIVO ============
P('Mapa de Economia Circular', titulo)
P('Estado de São Paulo — Documento Técnico Completo', sub)
P(f'Processo, dados, método, insights e lacunas · Revolução Circular, Geração 2027 (GD 1) · SENAC SP · {DATA_DOC}', sub)
SP_(6)
story.append(HRFlowable(width='100%', thickness=2, color=VERDE_MED, spaceAfter=12))

P('Sumário executivo', h1)
P(f'Este documento descreve, de forma completa, o trabalho realizado até o momento no projeto '
  f'Mapa de Economia Circular do estado de São Paulo: as fontes de dados usadas, o método de '
  f'extração e tratamento, o conteúdo dos mapas publicados, os insights que podem ser extraídos '
  f'da base atual, as conclusões possíveis dentro do que já foi levantado, e o que ainda falta '
  f'para atender integralmente ao escopo formal do projeto.'
  f'<br/><br/>'
  f'Em números: <b>{total_base_fmt} empresas</b> de resíduos sólidos urbanos identificadas via '
  f'CNPJ da Receita Federal (<b>{pct_geo}</b> geocodificadas), <b>239 usinas</b> de energia por '
  f'biogás/biomassa via ANEEL, agregadas por <b>16 Regiões Administrativas</b> e classificadas em '
  f'<b>6 categorias circulares</b> da ISO 59000 — mais um balde não-circular de '
  f'tratamento/disposição —, somando <b>{total_mapa_fmt} iniciativas</b> '
  f'georreferenciadas com cobertura de <b>{pct_cobertura}</b> dos municípios do estado. Os dados '
  f'estão publicados em uma <b>aplicação única com cinco temas</b>: Hub Circular por Região '
  f'Administrativa (com índice de maturidade e navegação Estado - Região - Município - empresas), '
  f'Tratamento de resíduos, Ciclo biológico, Reuso e Contexto do município.', resumo_box)

SP_(10)
P('Publicado em:', h2)
# NAO reintroduzir links para mapa_hub_circular.html, mapa_calor.html ou
# mapa_economia_circular.html: sao HTMLs de setembro/2026, gerados sobre a base
# antiga de 10.509 estabelecimentos (8.958 pontos cada) e nao sao mais regerados.
# Quem clicasse neles veria pouco mais da metade dos pontos da base atual.
P('— Aplicação única, com os cinco temas (Hub Circular, Tratamento de resíduos, Ciclo '
  'biológico, Reuso e Contexto do município): <link href="https://helanmatos.github.io/mapa-economia-circular-sp/">'
  'helanmatos.github.io/mapa-economia-circular-sp</link>', item)
P('— Repositório (código e dados): <link href="https://github.com/helanmatos/mapa-economia-circular-sp">'
  'github.com/helanmatos/mapa-economia-circular-sp</link>', item)

story.append(PageBreak())

# ============ 1. OBJETIVO E CONTEXTO ============
P('1. Objetivo e contexto do projeto', h1)
P('O projeto se insere no programa <b>Revolução Circular</b> (Geração 2027, GD 1) do SENAC SP, '
  'especificado no documento formal "Escopo de Construção para Mapa da Economia Circular – Estado '
  'de SP" (especialista Maiara Scarparo Rodrigues Esteves). O objetivo integrado definido no escopo '
  'é realizar um mapeamento sistemático das iniciativas de economia circular no estado, para: '
  'diagnosticar o estágio do ecossistema, subsidiar políticas públicas, e permitir benchmarking '
  'entre regiões.')
P('O escopo formal define <b>3 setores</b> centrais (resíduos sólidos urbanos, energia via biogás/'
  'biomassa, e logística reversa), pede classificação por <b>6 categorias circulares</b> da ISO '
  '59000 (reuso, reciclagem, remanufatura, bioeconomia, logística reversa, valorização energética), '
  'e uma matriz de dados por iniciativa incluindo tipo de organização, escala, estágio de '
  'maturidade e impacto (ambiental/econômico/social) — além de recomendar múltiplas fontes '
  '(institucionais, privadas, terceiro setor, academia).')
P('Este documento cobre o que foi construído até agora: a camada de dados de <b>resíduos sólidos '
  'urbanos</b> (via CNPJ) e <b>energia</b> (via ANEEL), enriquecida com Região Administrativa, '
  'categoria circular, contexto socioeconômico (IBGE/Ipeadata) e as três fontes de saneamento '
  'liberadas com o fim do defeso eleitoral e integradas em 20/11/2026 (CETESB, SINISA e SINIR), '
  'publicada em uma aplicação única de cinco temas.')

# ============ 2. FONTES DE DADOS ============
P('2. Fontes de dados', h1)
P('Oito fontes de dados foram utilizadas, cada uma com propósito e cobertura distintos. As três '
  'últimas estavam bloqueadas pelo defeso eleitoral (04/07 a 25/10/2026) e entraram em 20/11/2026:')
fontes = [
    [Paragraph('Fonte', cel_b), Paragraph('Uso', cel_b), Paragraph('Cobertura', cel_b), Paragraph('Como foi obtida', cel_b)],
    [Paragraph('Receita Federal — CNPJ', cel), Paragraph('Empresas de resíduos sólidos, por CNAE', cel),
     Paragraph('Ativas, competência set/2026', cel), Paragraph('Dados Abertos do CNPJ, mirror Casa dos Dados (site oficial mudou de estrutura em jan/2026)', cel)],
    [Paragraph('ANEEL — SIGA', cel), Paragraph('Usinas de biogás/biomassa em operação', cel),
     Paragraph('Operação, jul/2026', cel), Paragraph('Dados Abertos da ANEEL (Sistema de Informações de Geração), já com coordenadas oficiais', cel)],
    [Paragraph('IBGE / Wikipédia', cel), Paragraph('Município -> Região Administrativa (RA)', cel),
     Paragraph('645 municípios, 16 RAs', cel), Paragraph('Tabela extraída via pandas.read_html de fonte não-governamental (ver limitações, seção 4)', cel)],
    [Paragraph('IBGE — API de agregados', cel), Paragraph('População municipal', cel),
     Paragraph('Estimativa 2026 + Censo 2022, 645/645', cel), Paragraph('API pública servicodados.ibge.gov.br, casada por código IBGE', cel)],
    [Paragraph('Ipeadata (base do Atlas do Desenvolvimento Humano)', cel), Paragraph('IDHM e suas dimensões', cel),
     Paragraph('Censo 2010, 645/645', cel), Paragraph('OData4 do Ipeadata; o IDHM municipal só existe até 2010 (depois passou a sair da PNAD Contínua, de representatividade estadual)', cel)],
    [Paragraph('CETESB — Inventário Estadual de RSU', cel), Paragraph('Massa de resíduo (t/dia), IQR do aterro e destino', cel),
     Paragraph('Edição 2025 (publicada 04/11/2026), 645/645', cel), Paragraph('PDF oficial, extraído e validado contra o total que o próprio inventário declara', cel)],
    [Paragraph('SINISA (Ministério das Cidades)', cel), Paragraph('Coleta, coleta seletiva e recuperação de material', cel),
     Paragraph('Ano-base 2024, 616 dos 645 responderam', cel), Paragraph('Planilha oficial do sucessor do SNIS; o host migrou de app4.mdr.gov.br para cidades.gov.br', cel)],
    [Paragraph('SINIR (MMA)', cel), Paragraph('Organizações de catadoras e catadores', cel),
     Paragraph('Cadastro de 11/2026, 212 organizações em 110 municípios', cel), Paragraph('CSV do cadastro nacional; uma organização ocupa várias linhas do arquivo', cel)],
]
tbl_fontes = Table(fontes, colWidths=[3.3*cm, 4.2*cm, 3*cm, 6.5*cm])
tbl_fontes.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
]))
story.append(tbl_fontes)
SP_(8)
P('Os CNAEs de resíduos incluídos correspondem ao Grupo 38 da classificação CONCLA/IBGE (coleta, '
  'tratamento e disposição de resíduos; recuperação de materiais) mais o 3900-5/00 '
  '(descontaminação). CNAEs de energia em geral (3511-5/01, 3520-4/01) foram deliberadamente '
  'excluídos por serem genéricos demais — trariam qualquer usina/distribuidora de qualquer fonte '
  '(hídrica, fóssil, nuclear) e poluiriam a base; por isso energia foi tratada separadamente via '
  'ANEEL, que classifica cada usina por fonte de combustível.')

story.append(PageBreak())

# ============ 3. METODO / PIPELINE ============
P('3. Método — pipeline técnico', h1)
etapas = [
    ('1. Extração CNPJ', 'Download dos 10 arquivos de Estabelecimentos da Receita Federal (~5 GB, edição de 14/09/2026), filtrados EM STREAMING: o zip é lido e descartado sem que o arquivo descompactado toque o disco, porque só a parte 0 passaria de 20 GB. O filtro (SP + situação ativa + CNAE de resíduo) roda num parser de CSV que respeita aspas — não em awk, que não é parser de CSV e perdia 1,98% dos registros com ponto-e-vírgula dentro de campo. Quem lê o arquivo registra as linhas rejeitadas em vez de descartá-las em silêncio: ver seção 4.'),
    ('2. Geocodificação', 'Endereços convertidos em latitude/longitude via Nominatim/OpenStreetMap (gratuito, limite de 1 req/s). Estratégia em 3 tentativas por endereço: busca estruturada -> busca por texto livre -> aproximação pelo centro do CEP. Resultados fora do bounding box de SP são descartados (match ambíguo do geocodificador).'),
    ('3. Extração ANEEL', 'CSV público do SIGA (Sistema de Informações de Geração), filtrado por SP + origem "Biomassa" + fase "Operação". Já vem com coordenadas exatas — não precisa geocodificar. Classificado em Biogás (resíduos sólidos urbanos/animais) vs. Biomassa propriamente dita (agroindustrial/floresta).'),
    ('4. Enriquecimento', 'Duas camadas adicionadas: (a) Região Administrativa, via tabela de referência município->RA; (b) categoria circular ISO 59000, mapeando cada CNAE/tipo de energia para Reciclagem, Bioeconomia, Valorização energética ou Tratamento/disposição.'),
    ('5. Índice de maturidade', 'Para cada um dos 645 municípios, conta quantos dos 4 serviços da cadeia existem ali (coleta, reciclagem, tratamento/disposição, orgânicos). A classe de cada Região Administrativa é a média dos seus municípios, arredondada. Depende de casar o nome do município entre três fontes com grafias diferentes — ver seção 4.'),
    ('6. Geração do app', 'MapLibre GL JS (renderização em GPU, sem chave de API) com basemap CARTO Positron gratuito, numa aplicação única de cinco temas: Hub Circular por Região Administrativa (coroplético, com drill-down até a empresa), Tratamento de resíduos (sete camadas combináveis), Ciclo biológico (círculo crescendo com a potência até 100 MW, saturando daí para cima), Reuso (carregado sob demanda, em arquivo separado) e Contexto do município. Nos temas Tratamento, Ciclo e Reuso, os botões Pontos/Densidade alternam entre os pontos individuais e um mapa de calor — são modos mutuamente exclusivos, não camadas sobrepostas. Filtros por Região Administrativa e pelas sete camadas da cadeia (combináveis, com sub-filtro de material dentro de triagem); no Ciclo biológico, por fonte (compostagem, biogás, biomassa); no Reuso, por grupo de atividade — hoje um grupo só, comércio de usados e peças recuperadas, desde o corte da divisão 95 em 29/11/2026 (ver seção 4). Categoria circular, tipo de organização e porte são opções de COLORAÇÃO, não de filtro.'),
]
# A contagem sai da propria lista: a versao anterior dizia "5 etapas" com 6 na lista.
P('O processamento foi feito localmente com <b>DuckDB</b> (SQL analítico sobre arquivos, sem '
  f'depender de nuvem/BigQuery), em {len(etapas)} etapas sequenciais:')
for titulo_etapa, desc in etapas:
    P(f'<b>{titulo_etapa}</b> — {desc}', item)

SP_(6)
P('Decisões metodológicas relevantes:', h2)
P('— <b>Bounding box de SP</b>: coordenadas fora de um retângulo geográfico generoso do estado são '
  'descartadas (poucos casos de geocodificação ambígua que caem em outro estado).', item)
P('— <b>Encoding</b>: tanto o arquivo da Receita Federal quanto o da ANEEL continham bytes que o '
  'validador latin-1 do DuckDB rejeita — corrigido convertendo para UTF-8 via <i>iconv</i> antes de '
  'processar.', item)
# "a base alcança N" sai da contagem por categoria, não de um literal: a versão
# anterior dizia 3 e a tabela da seção 6.4, logo adiante, listava as seis.
_iso_alcanca = (f'todas as {len(ISO_CATEGORIAS)}' if len(ISO_NA_BASE) == len(ISO_CATEGORIAS)
                else f'{len(ISO_NA_BASE)} de {len(ISO_CATEGORIAS)}')
P(f'— <b>Categoria circular não é o mesmo que CNAE bruto</b>: das {len(ISO_CATEGORIAS)} categorias '
  f'da ISO 59000, a base alcança <b>{_iso_alcanca}</b> — {lista_pt(ISO_NA_BASE)}, em ordem de '
  f'tamanho, com a contagem de cada uma na seção 6.4. Optei por manter '
  f'"{BALDE_NAO_CIRCULAR}" como balde separado, em vez de forçar aterro/descontaminação dentro de '
  f'"Reciclagem" — são gestão linear de resíduos, não estratégia circular.', item)

# ============ 4. QUALIDADE E LIMITACOES DOS DADOS ============
story.append(PageBreak())
P('4. Qualidade e limitações dos dados', h1)
P(f'Da base de <b>{total_base_fmt} empresas</b>, <b>{total_geo_fmt} ({pct_geo})</b> foram '
  f'geocodificadas com sucesso. O detalhamento por status:')

# A tabela PERCORRE o que existe em status_geo. A versao anterior listava os status
# um a um escritos a mao, e quando a 2a passada por CEP entrou com dois status novos
# (cep_brasilapi e cep_awesomeapi) eles simplesmente nao apareceram: a coluna somava
# 12.780 de 15.371 sem que nada acusasse. Status novo entra sozinho daqui em diante.
ROTULO_STATUS = {
    'endereco_estruturado': 'Endereço estruturado (match direto)',
    'endereco_livre': 'Endereço livre (fallback)',
    'cep_aproximado': 'CEP aproximado, via Nominatim (fallback da 1ª passada)',
    'cep_brasilapi': 'CEP via BrasilAPI (2ª passada)',
    'cep_awesomeapi': 'CEP via AwesomeAPI (2ª passada, reserva)',
    'falhou': 'Falhou (sem coordenada)',
    'fora_dos_limites_sp': 'Fora dos limites de SP (descartado)',
    'nao_processado': 'Não processado',
}
dados_status = [[Paragraph('Status', cel_b), Paragraph('Linhas', cel_b), Paragraph('%', cel_b)]]
for _stat, _n in sorted(status_geo.items(), key=lambda x: -x[1]):
    _p = 100 * _n / total_base
    _pct = (num(_p) if _p >= 0.1 else num(_p, 2)) + '%'
    dados_status.append([Paragraph(ROTULO_STATUS.get(_stat, _stat), cel),
                         Paragraph(fmt(_n), cel), Paragraph(_pct, cel)])
dados_status.append([Paragraph('<b>Total</b>', cel), Paragraph(f'<b>{fmt(sum(status_geo.values()))}</b>', cel),
                     Paragraph('<b>100,0%</b>', cel)])
assert sum(status_geo.values()) == total_base, (sum(status_geo.values()), total_base)
tbl_status = Table(dados_status, colWidths=[9*cm, 3*cm, 3*cm])
tbl_status.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('BACKGROUND', (0, 4), (-1, 4), VERMELHO_CLARO),
    ('ROWBACKGROUNDS', (0, 1), (-1, 3), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
]))
story.append(tbl_status)
SP_(8)
# NAO descrever os residuais como "lacuna do OSM": eles RECEBERAM coordenada de CEP;
# o que os deixou de fora foi a validacao contra o poligono do municipio.
_mun_resid = sorted({_r['municipio'].title() for _r in _linhas_geo if not _r['latitude']})
P(f'Os {fmt(TOTAL_SEM_COORD)} estabelecimentos sem coordenada (<b>{pct_falhou}</b>) não são lacuna '
  'remanescente do OpenStreetMap: a segunda passada achou coordenada de CEP para todos eles, mas '
  'o ponto caiu <b>fora do polígono do município declarado no CNPJ</b> e foi descartado pela '
  f'validação. São {len(_mun_resid)} municípios: {", ".join(_mun_resid)}. Preferiu-se não '
  'posicionar a deixar um ponto no lugar errado.')
P(f'A <b>cobertura territorial</b> (municípios com ao menos uma iniciativa mapeada) é de '
  f'<b>{pct_cobertura}</b> ({N_COBERTOS} de {N_MUN_TOTAL} municípios). Os {N_SEM_COB} restantes não têm nenhuma '
  'iniciativa identificada nesta etapa — o que reflete a fonte usada, não necessariamente ausência '
  'real de atividade econômica de resíduos ali.')
P('<b>Geocodificação em duas passadas</b>', h2)
_f_pior, _f_melhor = GEO['falha_ra_primeira'][0], GEO['falha_ra_primeira'][-1]
P(f'A primeira passada usou o Nominatim/OpenStreetMap e localizou '
  f'{fmt(GEO["primeira_passada"])} dos {fmt(GEO["total"])} endereços '
  f'({num(GEO["pct_primeira"])}%). A <b>taxa</b> de falha era maior no interior, onde o OSM mapeia '
  f'mal as ruas: de {num(_f_melhor[1]["pct"])}% na {_f_melhor[0]} a {num(_f_pior[1]["pct"])}% na '
  f'{_f_pior[0]}. Mas o <b>volume</b> é metropolitano: dos {fmt(GEO["faltou_apos_primeira"])} que '
  f'faltaram, {fmt(FALHA_GSP)} ({num(100*FALHA_GSP/GEO["faltou_apos_primeira"])}%) estão na própria '
  f'1ª Grande SP e {fmt(FALHA_CAPITAL)} só na capital. A falha penalizava o interior na proporção, '
  'não no total:')
dados_vies = [[Paragraph('Região Administrativa', cel_b), Paragraph('Empresas', cel_b),
               Paragraph('Sem coordenada', cel_b), Paragraph('% de falha', cel_b)]]
for _ra, _d in FALHA_RA:
    dados_vies.append([Paragraph(_ra, cel), Paragraph(fmt(_d['total']), cel),
                       Paragraph(fmt(_d['sem_coord']), cel), Paragraph(num(_d['pct']) + '%', cel)])
tbl_vies = Table(dados_vies, colWidths=[6.4*cm, 3*cm, 3.6*cm, 3*cm])
tbl_vies.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('BACKGROUND', (0, 1), (-1, 4), VERMELHO_CLARO),
    ('BACKGROUND', (0, -2), (-1, -1), VERDE_CLARO),
    ('ROWBACKGROUNDS', (0, 5), (-1, -3), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_vies)
SP_(8)
P(f'<b>A segunda passada fechou essa lacuna.</b> Todos os {fmt(GEO["faltou_apos_primeira"])} '
  f'endereços têm CEP de 8 dígitos ({fmt(GEO["ceps_distintos"])} distintos), e o CEP tem '
  'coordenada em bases que não dependem do OpenStreetMap. Foram '
  'testadas quatro: a <b>BrasilAPI v2</b> devolveu coordenada para 97% dos CEPs de uma amostra, '
  'todas dentro do município correto; a AwesomeAPI respondeu 100% mas errou 8% (acerta o nome da '
  'cidade e devolve um ponto na Grande SP); ViaCEP não devolve coordenada; e o Photon erra o '
  'município. A BrasilAPI ficou como fonte principal e a AwesomeAPI como reserva.')
P('<b>Toda coordenada é validada contra o polígono do município declarado no CNPJ</b> e descartada '
  'se cair fora. É essa checagem que torna a reserva utilizável sem injetar erro grosseiro. '
  f'Resultado: <b>{fmt(GEO["segunda_passada"])} dos {fmt(GEO["faltou_apos_primeira"])} '
  f'recuperados</b>, {GEO["faltou_apos_primeira"] - GEO["segunda_passada"]} descartados. '
  f'Estabelecimentos sem coordenada caíram de {fmt(GEO["faltou_apos_primeira"])} para '
  f'{fmt(TOTAL_SEM_COORD)}, municípios sem nenhum ponto no mapa de {MUN_SEM_PIN_APOS_P1} para '
  f'{N_ZEROS_FALSOS}, e a pior taxa de falha regional de {num(_f_pior[1]["pct"])}% para '
  f'{PIOR_FALHA_FINAL}.')
P(f'<b>O índice não mudou com isso</b> — a distribuição continua {dist_mun} e a média '
  f'{media_estadual}. É o esperado: o índice é calculado por município, e o município sempre '
  'esteve preenchido em 100% dos registros. A segunda passada corrigiu o <b>mapa</b>, não a '
  'medida. Uma versão antiga do índice filtrava por coordenada e com isso perdia municípios '
  'inteiros; hoje esse filtro não faria diferença nenhuma — nenhum município tem todos os seus '
  f'estabelecimentos sem coordenada, então o índice sai igual com ou sem ele '
  f'({fmt(MUN_SEM_REGISTRO_SO_COM_COORD)} municípios sem infraestrutura nos dois casos).')
P(f'<b>Ressalva de precisão:</b> os {fmt(GEO["pontos_por_cep"])} pontos vindos de CEP '
  '<b>não têm precisão de rua</b>. Até 26/11/2026 este documento dizia que tinham, e a '
  'medição daquele dia desmentiu: a BrasilAPI devolve o centro do município para quase todo '
  'CEP — 45.264 CEPs consultados caem em 880 coordenadas, e os 12.025 CEPs da capital '
  'devolvem todos a Praça da Sé. A validação original não pegava isso porque só conferia se '
  'o ponto caía <i>dentro</i> do município, o que um centroide sempre satisfaz. O popup '
  'marca esses pontos como aproximados, e o índice não é afetado: ele é calculado por '
  'município, que vem do CNPJ.')

# A ressalva acima cobre só a base de resíduos. A ampliação continua sendo a
# maior das duas camadas e passou por uma coleta própria em 26-27/11/2026, com
# três níveis de precisão.
#
# ERA "quatro vezes maior" (58.647 pontos de reuso contra 15.371 de resíduo).
# Ficou falso em 29/11/2026, com a saída da divisão 95: a camada de reuso caiu
# para 14.211, menor que a base de resíduos, e a ampliação inteira ficou pouco
# acima dela. Comparação de ordem de grandeza escrita à mão envelhece junto com
# o recorte — por isso aqui ela não traz mais número.
#
# O filtro por CNAE é o mesmo de t_amp e pela mesma razão: lido cru, este
# contador somaria os 44.436 estabelecimentos de reparação que saíram do recorte.
_AMP_PREC = _collections_doc.Counter(
    ('num' if (r['geocode_status'] or '').startswith('endereco')
     else 'rua' if (r['geocode_status'] or '').startswith('logradouro')
     else 'cep' if (r['geocode_status'] or '').startswith('cep') else '')
    for r in _csv.DictReader(open('empresas_sp_ampliacao_enriquecido.csv', encoding='utf-8'))
    if r['latitude'] and r['cnae_principal'] in CNAES_DO_MAPA)
P(f'<b>Precisão da ampliação.</b> Os {fmt(sum(_AMP_PREC.values()))} estabelecimentos da '
  'ampliação que hoje estão no mapa chegaram localizados só pelo CEP e passaram por coleta '
  'própria em 26 e 27 de novembro, quase 35 horas no Nominatim. Hoje '
  f'{fmt(_AMP_PREC["num"])} estão no endereço completo (logística reversa e remanufatura), '
  f'{fmt(_AMP_PREC["rua"])} no logradouro sem o número (reuso, consultado por rua porque o '
  'volume não cabia de outro jeito) e '
  f'{fmt(_AMP_PREC["cep"])} permanecem no centro do município, por não terem sido encontrados. '
  'O popup diz, em cada ponto, em qual dos três casos ele está.')

P('<b>Casamento de nomes entre fontes</b>: as três fontes grafam o mesmo município de formas '
  'diferentes — a Receita Federal em maiúsculas sem acento, a ANEEL com acento e capitalização '
  'normal, o IBGE com a grafia oficial. Duas delas ainda divergem entre si em dois municípios '
  '(Luis/Luiz Antônio e São João do Pau d\'Alho, com e sem hífen), e a ANEEL usa acento agudo '
  'solto no lugar do apóstrofo em Santa Bárbara d\'Oeste. Todo cruzamento passa por uma única '
  'chave canônica; normalizar só um dos lados faz o cruzamento falhar em silêncio, sem erro e sem '
  'linha faltando — apenas com um número menor. Foi o que aconteceu numa versão anterior deste '
  'índice: 105 das 239 usinas de energia (44%, todas em municípios acentuados) ficavam fora do '
  'cálculo de maturidade. Corrigido, o índice passou a casar 238 das 239 usinas — a única que '
  'sobra tem "Não Informado" no campo de município na origem.')
P('<b>Correção de 21/11/2026 — as 6 categorias da ISO 59000 têm CNAE próprio</b>', h2)
P(AMP.paragrafo_correcao())
P(AMP.paragrafo_resultado())
P(AMP.paragrafo_criterio())
P(AMP.paragrafo_exclusao())
# O corte de 29/11/2026 tem seção própria porque muda o tamanho e o nome de uma
# camada publicada, e porque o custo dele precisa ficar registrado, não escondido:
# o setor Eletroeletrônicos da PNRS deixou de ter CNAE no mapa. O texto vem de
# AMP.paragrafo_corte_reparo() para os quatro documentos contarem a MESMA história
# com os MESMOS números — foi reescrever a explicação em cada arquivo que já
# produziu, neste projeto, quatro versões divergentes do mesmo fato.
P('<b>Corte de 29/11/2026 — a camada "Reuso e reparo" passou a ser "Reuso"</b>', h2)
P(AMP.paragrafo_corte_reparo())
P('O que permanece verdadeiro da análise anterior é mais estreito: logística reversa é também uma '
  '<i>função</i> prevista na PNRS (Lei 12.305/2010), exercida por empresas classificadas em CNAEs de '
  'varejo e transporte que esta fonte não alcança. Os CNAEs de atacado de resíduos e sucatas captam a '
  'camada de intermediação do material, não o conjunto das obrigações de logística reversa — para '
  'isso continua sendo necessário o módulo do SINIR, que o MMA ainda não publica.')

# ============ 5. CONTEUDO DOS MAPAS ============
story.append(PageBreak())
P('5. Conteúdo dos mapas publicados', h1)
P('As visualizações foram unificadas em <b>uma única aplicação com cinco temas</b>, navegáveis '
  'por abas. Os dados são carregados uma vez só e o que muda entre os temas é filtro, cor e '
  'visibilidade de camada — por isso a troca é instantânea, sem recarregar nada. O '
  'enquadramento, porém, não é herdado: sair do Hub reenquadra o mapa na Região Administrativa '
  'filtrada ou no estado inteiro, e voltar ao Hub retoma o drill-down onde estava. É proposital — '
  'herdar o enquadramento do tema anterior deixava o estado minúsculo num canto. Os temas:')

P('5.1 Hub Circular por Região Administrativa', h2)
P('É o mapa mais estratégico dos três, e nasceu da reformulação proposta na reunião de produto de '
  f'07/09/2026: em vez de despejar {fmt(total_mapa)} pontos na tela, olhar primeiro a infraestrutura de cada '
  'região. O estado aparece dividido nas 16 Regiões Administrativas, coloridas por maturidade. '
  'Clicando numa região, ela se abre nos seus municípios, também coloridos; clicando num município, '
  'aparecem os pinos de cada empresa e usina. A navegação tem trilha (Estado - Região - Município) '
  'e botão de voltar.')
P('<b>O índice tem duas leituras, e a escala acompanha o nível de navegação</b> — média '
  'municipal no estado, escada nomeada no município. Não é preferência estética; é o que os '
  'dados sustentam, pelos motivos abaixo.')
P(f'— <b>Nível do município</b>: quantos dos 4 serviços existem ali. Dos {n_mun_total} municípios do '
  f'estado, {dist_mun[0]} estão no nível 0, {dist_mun[1]} no nível 1, {dist_mun[2]} no nível 2, '
  f'{dist_mun[3]} no nível 3 e apenas {dist_mun[4]} no nível 4 — média estadual de {media_estadual} '
  f'serviço por município.', item)
P('— <b>Classe da região</b>: a média dos seus municípios, arredondada. Não é a contagem de serviços '
  'da região, e por isso os dois rótulos são escritos de formas diferentes no mapa — a região fala em '
  '"média por município", o município fala em "N de 4 serviços". A leitura literal (quais serviços '
  'existem em algum ponto da região) continua disponível no popup, em linha própria.', item)
P('<b>A escada composicional no município.</b> A reunião descreveu a maturidade pelo que o '
  'lugar TEM, não por quantos itens tem: básico é coleta + reciclagem, estruturado acrescenta '
  'tratamento, circular acrescenta orgânicos. Essa leitura é melhor no município porque prioriza '
  f'o tratamento/disposição, que é o elo escasso do estado — {fmt(_conta_elem["tratamento_disposicao"])} '
  f'estabelecimentos, contra {fmt(_conta_elem["coleta"])} de coleta e {fmt(_conta_elem["reciclagem"])} '
  'de triagem. Tratar "orgânicos" e "tratamento" como equivalentes, que é o que a contagem faz, '
  'apaga justamente a escassez que importa.')
P(f'Aplicada aos {n_mun_total} municípios, a escada mostra {fmt(dist_estagio["circular"])} circulares, '
  f'{fmt(dist_estagio["estruturado"])} estruturados, {fmt(dist_estagio["basico"])} básicos, '
  f'<b>{fmt(dist_estagio["incipiente"])} incipientes</b> e {fmt(dist_estagio["sem"])} sem nenhuma '
  f'infraestrutura. Os "incipientes" — {round(100*dist_estagio["incipiente"]/n_mun_total)}% do '
  'estado — têm algum serviço mas não fecham nem coleta + reciclagem; a contagem simples os '
  f'misturava com quem já tem a base montada. As duas escalas discordam em {DISC_TOTAL} '
  f'municípios: {DISC_3_PARA_BASICO} que a contagem chama de "quase completo" a escada mantém em '
  f'"básico" por falta de tratamento; {DISC_2_PARA_INCIP} que a contagem chama de "intermediário" '
  f'ela rebaixa a "incipiente" por não fecharem coleta + reciclagem ({DISC_SO_SEM_COLETA} só sem '
  f'coleta, {DISC_SO_SEM_RECIC} só sem reciclagem, {DISC_SEM_AMBOS} sem as duas); e {DISC_OUTROS} '
  'de nível 3 que ela também rebaixa a "incipiente".')
P('<b>Por que a escada NÃO serve para a região.</b> Agregada por Região Administrativa, ela volta '
  'a medir presença "em algum ponto do território" — exatamente o defeito que a média veio '
  f'corrigir. Por ela, {RA_CIRCULAR_PELA_ESCADA} das {RA_TOTAL} regiões seriam "circulares" — '
  'nesse nível ela quase não separa nada. Entre elas está a 9ª Araçatuba, que tem '
  f'<b>{"um único" if TRAT_ARACATUBA == 1 else TRAT_ARACATUBA}</b> estabelecimento de tratamento e '
  f'{PCT_VAZIO_ARACATUBA} dos municípios sem nenhum registro. No app, forçar a escada no '
  'nível estadual exibe um aviso explicando o que aquela leitura esconde.')
P('A escolha da média em vez da presença regional é o que dá sentido ao mapa. Pela regra anterior, '
  'bastava um único município ter tratamento para a região inteira ser pintada como "circular '
  f'completa", e {RA_NIVEL_MAX_REGRA_ANTIGA} das {RA_TOTAL} regiões apareciam no nível máximo — '
  'a régua não separava quase nada. O caso mais claro era a 8ª São José do Rio Preto, pintada do '
  f'mesmo verde-escuro que a 1ª Grande SP e a 2ª Santos tendo {PCT_VAZIO_SJRP} dos seus municípios '
  'sem nenhum registro, contra zero nas outras duas.')
P('Uma <b>hachura diagonal</b> sobre o polígono codifica a fatia de municípios sem nenhum registro — '
  'um segundo canal, independente da cor, e o único que sobrevive à impressão em preto-e-branco. '
  f"Hoje {len(ras_por_hachura.get('liso', []))} regiões saem lisas, "
  f"{len(ras_por_hachura.get('leve', []))} com hachura leve e {len(ras_por_hachura.get('forte', []))} "
  'com hachura forte. Há ainda uma trava que rebaixa a classe de regiões muito vazias; vale registrar '
  'que, com os dados atuais, <b>ela não chega a ser acionada em nenhuma das 16 regiões</b> — é uma '
  'salvaguarda para o caso de uma região com média alta concentrada em poucos municípios, situação '
  'que hoje não ocorre.')

P('5.2 Tratamento de resíduos — sete camadas combináveis', h2)
P('Atende ao pedido de sair da visão ponto-a-ponto e olhar a cadeia por função. As sete '
  'camadas — as cinco pedidas na reunião, mais logística reversa e remanufatura, acrescentadas em '
  '21/11/2026 — podem ser ligadas e desligadas independentemente e vistas em conjunto: dá para '
  f'cruzar coleta ({fmt(conta_camada["coleta"])} estabelecimentos) com triagem '
  f'({fmt(conta_camada["triagem"])}), ou isolar descontaminação ({fmt(conta_camada["descontaminacao"])}), '
  f'tratamento e disposição ({fmt(conta_camada["tratamento"])}) e orgânicos ({fmt(conta_camada["organicos"])}).')
P('O tema alterna ainda entre colorir os pontos por <b>camada da cadeia</b> ou por '
  '<b>categoria circular da ISO 59000</b> — que é o item 4 do escopo formal. Nessa segunda '
  f'leitura, Reciclagem soma {fmt(por_categoria.get("Reciclagem", 0))} iniciativas, Valorização '
  f'energética {fmt(por_categoria.get("Valorização energética", 0))}, Tratamento/disposição '
  f'{fmt(por_categoria.get("Tratamento/disposição", 0))} e Bioeconomia '
  f'{fmt(por_categoria.get("Bioeconomia", 0))}, Reuso {fmt(por_categoria.get("Reuso", 0))}, '
  f'Logística reversa {fmt(por_categoria.get("Logística reversa", 0))} e Remanufatura '
  f'{fmt(por_categoria.get("Remanufatura", 0))}. Até 21/11/2026 estas três últimas apareciam '
  'na legenda com zero, e este documento apresentava o zero como achado; era limite do recorte '
  'de dez CNAEs, não da fonte (ver seção 4).')
P('Dentro de "triagem e recuperação" há a sub-camada de <b>material recuperado</b>. Aqui o '
  'documento precisa ser honesto sobre um limite da fonte: a reunião pediu metal, plástico, '
  'papel, vidro, orgânico e construção civil, mas <b>só metal e plástico têm CNAE próprio</b> '
  f'na Receita Federal — metal ({fmt(conta_material["metal"])} estabelecimentos, CNAEs 3831-9/01 '
  f'e 3831-9/99) e plástico ({fmt(conta_material["plastico"])}, CNAE 3832-7/00). Papel, vidro e '
  f'construção civil caem todos no código genérico 3839-4/99 ({fmt(conta_material["outros"])} '
  'estabelecimentos) e são indistinguíveis entre si por esta fonte. Em vez de simular uma '
  'separação que o dado não sustenta, o terceiro balde é rotulado pelo que ele realmente é.')

P('5.3 Ciclo biológico', h2)
P(f'Reúne as {fmt(conta_ciclo["compostagem"] + conta_ciclo["biogas"] + conta_ciclo["biomassa"])} '
  f'unidades do ciclo orgânico: compostagem ({fmt(conta_ciclo["compostagem"])} usinas, via CNPJ), '
  f'biogás ({fmt(conta_ciclo["biogas"])} usinas, {num(mw_ciclo["biogas"])} MW) e biomassa '
  f'energética ({fmt(conta_ciclo["biomassa"])} usinas, {num(mw_ciclo["biomassa"])} MW). O raio de '
  'cada círculo cresce com a potência outorgada até 100 MW e satura daí para cima — sem isso, '
  'uma usina de 300 MW apagaria o resto do mapa, e uma de 0,5 MW '
  'não podem ter o mesmo peso visual. O padrão que salta é a concentração da biomassa no '
  'cinturão canavieiro — o oposto geográfico da concentração de resíduos sólidos.')

P('5.4 Contexto do município', h2)
P('Cruza o índice de maturidade com <b>nove variáveis municipais</b>, em camadas alternáveis: '
  '<b>população</b>, <b>densidade por km²</b> e <b>pessoal ocupado na indústria</b> '
  '(CEMPRE/IBGE), <b>IDHM</b> (base do Atlas do Desenvolvimento Humano, via '
  'Ipeadata) no perfil do município; <b>massa de RSU</b> e <b>IQR do aterro</b> (Inventário da '
  'CETESB); <b>cobertura de coleta seletiva</b> e <b>recuperação de material</b> (SINISA); e as '
  '<b>organizações de catadoras e catadores</b> (SINIR), estas como pontos sobre o mapa. As '
  'cinco últimas entraram em 20/11/2026, depois do defeso eleitoral. O IDHM municipal disponível é '
  'o de <b>2010</b> — não por escolha de fonte, mas porque é o mais recente que existe: depois do '
  'Censo 2010 o índice passou a ser calculado com a PNAD Contínua, que só tem representatividade '
  'estadual, e a versão com o Censo 2022 ainda não foi publicada. O app declara essa defasagem '
  'na própria legenda. O cruzamento das duas camadas é o achado da seção 6.6.')

P('5.5 Pontos e densidade, dentro dos temas', h2)
P('<b>Pontos</b> — nos temas Tratamento de resíduos e Ciclo biológico cada iniciativa é um ponto '
  'individual, colorido pela sua camada. Ao clicar num ponto, o popup mostra nome, CNAE ou tipo de '
  'combustível, endereço/município e, quando for o caso, o aviso de localização aproximada. O '
  'painel lateral traz contadores em tempo real, filtro por Região Administrativa, a alternância '
  'Pontos | Densidade, checkboxes pelas sete camadas da cadeia e, no tema Tratamento, o seletor '
  '"Colorir por", com quatro opções: Camada da cadeia, Categoria circular (as seis da ISO 59000, '
  'todas com contagem real desde 21/11/2026, mais o balde de Tratamento/disposição), Tipo de '
  'organização e Porte da empresa.', item)
P('<b>Densidade</b> — modo alternativo dentro dos temas Tratamento, Ciclo biológico e Reuso, que troca '
  'os pontos por um mapa de calor, útil para identificar concentrações e vazios sem a poluição '
  'visual de milhares de pontos sobrepostos. Pontos e densidade são <b>mutuamente exclusivos</b>: '
  'ligar um desliga o outro, e não há sobreposição nem transição por zoom.', item)
P('Os temas <b>Tratamento de resíduos</b> e <b>Ciclo biológico</b> têm filtro por <b>Região '
  'Administrativa</b> (dropdown com as 16 RAs do estado) e alternam entre pontos individuais e '
  'densidade; o Hub navega por drill-down e o Contexto não tem filtro de RA. A troca entre temas é '
  'por abas da mesma página, sem recarregar nada. O painel lateral pode ser recolhido em qualquer '
  'largura, e some por padrão em telas de até 760px. No Hub Circular, como em tela sem hover o '
  'popup nunca apareceria, o primeiro toque numa região mostra os dados e o segundo entra nela.')
P('Tecnicamente, o mapa é um arquivo HTML autocontido (MapLibre GL JS via CDN, sem servidor '
  'próprio necessário) publicado como GitHub Pages, com todos os dados embutidos no próprio '
  'arquivo.')

# ============ 6. INSIGHTS ============
story.append(PageBreak())
P('6. Insights extraídos da base atual', h1)

P('6.1 Distribuição por atividade (resíduos)', h2)
dados_cnae = [[Paragraph('CNAE', cel_b), Paragraph('Descrição', cel_b), Paragraph('Empresas', cel_b)]]
for cod, desc in CNAE_DESC.items():
    dados_cnae.append([Paragraph(f'{cod[:4]}-{cod[4]}/{cod[5:]}', cel), Paragraph(desc, cel), Paragraph(fmt(por_cnae.get(cod,0)), cel)])
tbl_cnae = Table(dados_cnae, colWidths=[2.5*cm, 10.5*cm, 3*cm])
tbl_cnae.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_cnae)
SP_(6)
P('Coleta de resíduos não-perigosos e recuperação de plásticos/sucata metálica dominam — coerente '
  'com um estado altamente urbanizado e industrializado.')

P('6.2 Energia: concentração geográfica clara', h2)
P(f'Das {fmt(total_energia)} usinas, {fmt(226)} são de biomassa propriamente dita '
  f'({mw_biomassa} MW, majoritariamente bagaço de cana) e {fmt(13)} de biogás ({mw_biogas} MW, '
  f'aterro/dejetos). A distribuição geográfica no mapa mostra concentração quase total no cinturão '
  f'canavieiro do interior ({TOP3_ENERGIA}) — o oposto do padrão de '
  'resíduos sólidos, que se concentra na Grande SP. Isso sugere que <b>diagnósticos regionais de '
  'economia circular precisam necessariamente olhar setor por setor</b>, já que um único ranking '
  'geral esconderia essa divisão.')

P('6.3 Concentração regional e "desertos circulares"', h2)
dados_ra = [[Paragraph('Região Administrativa', cel_b), Paragraph('Iniciativas', cel_b), Paragraph('Municípios', cel_b), Paragraph('Iniciativas/Município', cel_b)]]
for ra, n, qtd, norm, _cheio in por_ra:
    norm_fmt = f'{norm}'.replace('.', ',')
    dados_ra.append([Paragraph(ra, cel), Paragraph(fmt(n), cel), Paragraph(str(qtd), cel), Paragraph(norm_fmt, cel)])
tbl_ra = Table(dados_ra, colWidths=[6*cm, 3*cm, 3*cm, 4*cm])
tbl_ra.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('BACKGROUND', (0, 1), (-1, 3), VERMELHO_CLARO),
    ('BACKGROUND', (0, -1), (-1, -1), VERDE_CLARO),
    ('ROWBACKGROUNDS', (0, 4), (-1, -2), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_ra)
SP_(6)
_d3 = [(r[0].split(' ', 1)[-1], num(r[4])) for r in por_ra[:3]]
_topo = por_ra[-1]
P(f'Em vermelho, as 3 RAs com menor densidade de iniciativas por município: '
  f'<b>{_d3[0][0]} ({_d3[0][1]})</b>, <b>{_d3[1][0]} ({_d3[1][1]})</b> e '
  f'<b>{_d3[2][0]} ({_d3[2][1]})</b>. Itapeva e Registro (Vale do Ribeira) são as duas Regiões '
  f'Administrativas de menor IDHM do estado ({IDHM_ITAPEVA} e {IDHM_REGISTRO}, contra '
  f'{IDHM_3A_MENOR} da terceira colocada) — o achado bate com o que já se sabe dessas regiões, o '
  f'que dá credibilidade à leitura. Em verde, a <b>{_topo[0].split(" ", 1)[-1]}</b>, com '
  f'<b>{num(_topo[4])}</b> iniciativas por município — '
  f'{num(_topo[4] / por_ra[0][4])}× a região mais carente.')

# Ordenado por tamanho, não por uma ordem fixa que deixava Reuso, Remanufatura e
# Logística reversa no fim pintadas de vermelho como "as três zeradas". Depois da
# ampliação de 21/11/2026 elas não são zero.
#
# E é por ser ordenada que esta tabela sobreviveu ao corte de 29/11/2026 sem
# mentir: o Reuso era a maior categoria do mapa e, com a saída da divisão 95,
# caiu para segundo, atrás da Reciclagem por margem estreita. Ordem fixa escrita
# à mão teria continuado afirmando a liderança antiga. O título e a prosa abaixo
# também leem as duas primeiras posições da lista, em vez de nomeá-las.
ordem_circ = [c for c, _ in sorted(por_categoria.items(), key=lambda kv: -kv[1]) if c]

# O título dizia "desequilíbrio estrutural". Era verdade enquanto o Reuso tinha
# 58.647 iniciativas e dominava o conjunto; depois do corte da divisão 95 as
# duas primeiras ficaram a pouco mais de um ponto percentual uma da outra, e o
# título passou a afirmar o contrário do que a própria tabela mostra. Agora a
# distância entre as duas primeiras é que escolhe a palavra.
_c1, _c2 = ordem_circ[0], ordem_circ[1]
_n1, _n2 = por_categoria[_c1], por_categoria[_c2]
_pct1, _pct2 = num(100 * _n1 / total_circular), num(100 * _n2 / total_circular)
_DIF_EMPATE_PP = 2.0  # abaixo disso as duas primeiras são "lado a lado"
_empatadas = 100 * (_n1 - _n2) / total_circular < _DIF_EMPATE_PP

P(f'6.4 Categoria circular: {_c1} e {_c2} lado a lado' if _empatadas
  else f'6.4 Categoria circular: {_c1} à frente de {_c2}', h2)
dados_circ = [[Paragraph('Categoria', cel_b), Paragraph('Iniciativas', cel_b), Paragraph('%', cel_b)]]
for cat in ordem_circ:
    n = por_categoria.get(cat, 0)
    dados_circ.append([Paragraph(cat, cel), Paragraph(fmt(n) if n else '0', cel), Paragraph(num(100*n/total_circular) + '%' if n else '—', cel)])
tbl_circ = Table(dados_circ, colWidths=[7*cm, 4*cm, 3*cm])
tbl_circ.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_circ)
SP_(6)
# A prosa descreve o que a tabela mostra AGORA, e todos os números saem dela: as
# duas primeiras posições, a soma das duas e as duas últimas categorias
# circulares. Antes desta correção o texto introduzia a tabela como prova de um
# "desequilíbrio estrutural" entre as duas primeiras — que a tabela desmente.
_cauda = ISO_NA_BASE[-2:]
_n_cauda = sum(por_categoria.get(c, 0) for c in _cauda)
_topo_frase = (
    f'<b>{_c1}</b> e <b>{_c2}</b> estão lado a lado no topo: {_pct1}% e {_pct2}% do conjunto, '
    f'{fmt(_n1)} contra {fmt(_n2)} iniciativas, {fmt(_n1 - _n2)} de diferença.'
) if _empatadas else (
    f'<b>{_c1}</b> é a maior categoria do mapa, com {_pct1}% do conjunto e {fmt(_n1)} '
    f'iniciativas, à frente de <b>{_c2}</b>, com {_pct2}% e {fmt(_n2)}.'
)
P(f'{_topo_frase} Juntas, as duas respondem por '
  f'{num(100 * (_n1 + _n2) / total_circular)}% de tudo o que está no mapa, enquanto '
  f'{lista_pt(_cauda)} somam {fmt(_n_cauda)} pontos '
  f'({num(100 * _n_cauda / total_circular)}%): a desproporção da tabela está entre o topo e a '
  f'cauda, não entre as duas primeiras. A leitura mudou '
  'duas vezes em novembro. Enquanto o recorte eram dez CNAEs da cadeia de resíduo sólido, '
  'Reciclagem dominava por construção do recorte, e reuso, remanufatura e logística reversa '
  'apareciam zeradas; a ampliação de 21/11/2026 pôs as três no lugar e o Reuso assumiu a '
  'liderança. O corte da divisão 95 em 29/11/2026 (seção 4) devolveu o primeiro lugar à '
  'Reciclagem: tirada a reparação, o que sobra de Reuso é o comércio de usados e de peças '
  'recuperadas. O Reuso continua sendo a categoria que menos se parece com infraestrutura de '
  'resíduo, e por isso vive em tema separado e fora do índice de maturidade (ver seção 4).')

P('6.5 Maturidade: o vazio está dentro das regiões, não entre elas', h2)
dados_mat = [[Paragraph('Nível do município', cel_b), Paragraph('Municípios', cel_b),
              Paragraph('%', cel_b), Paragraph('Leitura', cel_b)]]
leitura_nivel = {
    0: 'Nenhum dos 4 serviços mapeado',
    1: 'Apenas um serviço (quase sempre coleta ou reciclagem)',
    2: 'Dois serviços',
    3: 'Três serviços — falta um elo',
    4: 'Cadeia completa no próprio município',
}
for k in range(4, -1, -1):
    dados_mat.append([Paragraph(f'{k} — {NIVEL_INFO[k][0].split(" (")[0]}', cel),
                      Paragraph(fmt(dist_mun[k]), cel),
                      Paragraph(num(100*dist_mun[k]/n_mun_total) + '%', cel),
                      Paragraph(leitura_nivel[k], cel)])
tbl_mat = Table(dados_mat, colWidths=[4.6*cm, 2.4*cm, 1.8*cm, 7.2*cm])
tbl_mat.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('BACKGROUND', (0, 1), (-1, 1), VERDE_CLARO),
    ('BACKGROUND', (0, -1), (-1, -1), VERMELHO_CLARO),
    ('ROWBACKGROUNDS', (0, 2), (-1, -2), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (2, -1), 'RIGHT'),
    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_mat)
SP_(6)
P(f'Este é o achado mais forte do Hub Circular, e ele só aparece quando se desce ao município. '
  f'Apenas <b>{dist_mun[4]} municípios em {n_mun_total}</b> ({num(100*dist_mun[4]/n_mun_total)}%) têm a '
  f'cadeia completa, enquanto <b>{mun_sem_registro}</b> ({pct_sem_registro}) não têm nenhum dos quatro '
  f'serviços. A média estadual é de {media_estadual} serviço por município.')
P(f'No agregado por região o quadro parece muito melhor do que é: <b>todas as {RA_TOTAL} Regiões '
  'Administrativas têm pelo menos 3 dos 4 serviços presentes em algum ponto do seu território</b>, e '
  f'{RA_NIVEL_MAX_REGRA_ANTIGA} delas têm os 4. Ou seja, olhando só a região, o estado inteiro pareceria resolvido. A distância '
  'entre essas duas leituras — região aparentemente completa, municípios majoritariamente incompletos '
  '— é a informação útil: <b>o problema em São Paulo não é a ausência de infraestrutura circular na '
  'região, é a distância até ela dentro da própria região.</b>')
P('<b>Ressalva:</b> estes números já incluem as empresas sem coordenada, contadas pelo município '
  '(ver seção 4). A leitura correta de "sem infraestrutura" é "nenhum estabelecimento dos 4 '
  'serviços registrado na Receita Federal com sede naquele município" — o que não exclui operação '
  'informal, cooperativa não formalizada ou atendimento por município vizinho.')
P('Isso muda o tipo de política que faz sentido. Se o vazio fosse entre regiões, a resposta seria '
  'levar infraestrutura para as regiões desassistidas. Como o vazio é interno, a resposta passa mais '
  'por consórcios intermunicipais, logística de transbordo e escala compartilhada do que por novas '
  'instalações em cada município — algo que a leitura por região, sozinha, esconderia.')

P('6.6 O que prevê a infraestrutura circular não é a renda, é a escala', h2)
P('A reunião levantou a hipótese de que o vazio circular acompanharia o IDH baixo — a região de '
  'Registro foi citada como exemplo. Com os dados agora cruzados, a hipótese se confirma em '
  'direção, mas não em força, e o que aparece no lugar é mais acionável.')
dados_cruz = [
    [Paragraph('Nível do município', cel_b), Paragraph('Municípios', cel_b),
     Paragraph('IDHM médio', cel_b), Paragraph('População mediana', cel_b)],
]
for k in range(4, -1, -1):
    _sub = [x for x in _l if x[2] == k]
    dados_cruz.append([
        Paragraph(f'{k} — {NIVEL_INFO[k][0].split(" (")[0]}', cel),
        Paragraph(fmt(len(_sub)), cel),
        Paragraph(num(_st.mean([x[0] for x in _sub]), 3), cel),
        Paragraph(fmt(int(_st.median([x[1] for x in _sub]))), cel)])
tbl_cruz = Table(dados_cruz, colWidths=[5.4*cm, 2.6*cm, 3*cm, 5*cm])
tbl_cruz.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('BACKGROUND', (0, 1), (-1, 1), VERDE_CLARO),
    ('BACKGROUND', (0, -1), (-1, -1), VERMELHO_CLARO),
    ('ROWBACKGROUNDS', (0, 2), (-1, -2), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_cruz)
SP_(6)
P(f'A correlação entre maturidade e <b>tamanho da população</b> é de <b>{num(R_POP, 2)}</b> — '
  'medida sobre o <b>logaritmo</b> da população, porque ela é muito assimétrica: metade dos '
  'municípios do estado tem menos de 13 mil habitantes e a capital tem 11,9 milhões, e sobre o '
  f'valor bruto a correlação cai para {num(R_POP_BRUTA, 2)}, que mede a assimetria, não a '
  f'relação. Entre maturidade e <b>IDHM</b> é de <b>{num(R_IDHM, 2)}</b>. A população mediana salta de '
  f'<b>{fmt(POP_N0)}</b> habitantes nos municípios sem nenhum serviço para <b>{fmt(POP_N4)}</b> '
  f'nos que têm os quatro — um fator de {round(POP_N4/POP_N0)} vezes. No mesmo intervalo o IDHM '
  f'médio mal se move: {num(IDHM_N0, 3)} contra {num(IDHM_N4, 3)}.')
P('A leitura prática muda com isso. Se o determinante fosse a renda, a resposta seria política '
  'de desenvolvimento regional. Como o determinante é a <b>escala</b>, a resposta é arranjo '
  'intermunicipal: um município de 4 mil habitantes não sustenta um aterro licenciado nem uma '
  'usina de triagem, por mais rico que seja. Combinado com o achado da seção 6.5 — o vazio está '
  'dentro das regiões, não entre elas — isso aponta para consórcios, transbordo e escala '
  'compartilhada como o instrumento central, não para instalação nova em cada município.')
P('Vale registrar a ressalva metodológica: o IDHM é de 2010 e a população é estimativa atual. '
  'A defasagem não invalida a comparação (a hierarquia de IDH entre municípios é bastante '
  'estável no tempo), mas precisa estar declarada.')

# ============ 7. CONCLUSOES ============
story.append(PageBreak())
P('7. Conclusões possíveis com os dados atuais', h1)
P('— A <b>economia circular formal e registrada em SP</b>, no recorte resíduos + energia, está '
  f'fortemente concentrada na <b>Grande São Paulo</b> ({PCT_GSP_DOC}% de toda a base) e no <b>eixo Campinas–'
  'Sorocaba</b>, refletindo o padrão geral de industrialização e urbanização do estado.', item)
P('— Existe uma <b>divisão setorial nítida por geografia</b>: resíduos sólidos concentram-se nos '
  'polos urbanos/metropolitanos, enquanto energia (biogás/biomassa) concentra-se no interior '
  'agrícola — nenhuma política pública única serviria igualmente bem aos dois padrões.', item)
P('— Há <b>evidência concreta de "desertos circulares"</b> (Itapeva, Registro, Araçatuba). As duas '
  'primeiras são também as duas Regiões Administrativas de menor IDHM do estado — Itapeva em '
  f'{IDHM_ITAPEVA} e Registro em {IDHM_REGISTRO}, contra {IDHM_3A_MENOR} da terceira colocada —, o '
  'que sugere relação entre desenvolvimento econômico regional e presença de infraestrutura formal '
  'de economia circular. A ressalva da seção 6.6 continua valendo: a correlação com o tamanho da '
  'população é bem mais forte que a com o IDHM.', item)
P('— A <b>base atual mede a formalização</b> da economia circular (empresas registradas, usinas '
  'outorgadas), não a atividade circular em si. Iniciativas informais, cooperativas de catadores, '
  'programas públicos e ações de reuso/remanufatura/logística reversa não aparecem — qualquer '
  'leitura sobre "onde a economia circular é fraca" precisa ser lida como "onde a economia circular '
  '<i>formal e mensurável por CNPJ</i> é fraca", que é uma pergunta mais restrita do que a do '
  'escopo original.', item)

# ============ 8. O QUE FALTA ============
story.append(PageBreak())
P('8. O que falta dentro do escopo do projeto', h1)
P('Comparando o que foi construído com os 11 itens do escopo formal:')

status_escopo = [
    [Paragraph('Item do escopo', cel_b), Paragraph('Status', cel_b), Paragraph('Observação', cel_b)],
    [Paragraph('1. Objetivo integrado (diagnóstico, políticas, benchmarking)', cel), Paragraph('Parcial', cel_parcial), Paragraph('Base de dados e mapas prontos; análise formal de políticas públicas ainda não escrita como documento à parte', cel)],
    [Paragraph('2. Escopo geográfico por Região Administrativa', cel), Paragraph('Feito', cel_feito), Paragraph('16 RAs mapeadas e filtráveis', cel)],
    [Paragraph('3. Três setores (resíduos, energia, logística reversa)', cel), Paragraph('3 de 3', cel_feito), Paragraph(f'Logística reversa entrou em 21/11/2026: {AMP.milhar(AMP.LOGISTICA_REVERSA)} estabelecimentos de atacado de resíduos e sucatas, que são a camada de intermediação do material. O SINIR complementa com a obrigação declarada: 131 das 212 organizações de catadores declaram participar e 117 declaram comercializar crédito', cel)],
    [Paragraph('4. Seis categorias circulares (ISO 59000)', cel), Paragraph('6 de 6', cel_feito), Paragraph(f'Corrigido em 21/11/2026. As três que faltavam — reuso, remanufatura e logística reversa — TÊM CNAE próprio; o que havia era um recorte de 10 códigos restrito à cadeia de resíduo sólido. Somam {AMP.milhar(AMP.TOTAL)} estabelecimentos. O <b>Reuso</b> cobre o comércio de usados e de peças recuperadas ({AMP.milhar(AMP.REUSO)}): a reparação de objetos pessoais e domésticos saiu do recorte em 29/11/2026 por decisão de escopo, e com ela o setor Eletroeletrônicos da PNRS (seção 4)', cel)],
    # Os números do perfil cadastral saem de cadastro_numeros, apurados sobre o
    # recorte vigente. Escritos à mão, descreviam a extração inteira de 83.338
    # empresas (99,5% privadas, 92,7% microempresas, 356 cooperativas, 66 do
    # terceiro setor) — e não a base do mapa, que é menor desde o corte da
    # divisão 95.
    [Paragraph('5. Matriz de classificação (tipo, escala, maturidade, impacto)', cel), Paragraph('2 de 4', cel_parcial), Paragraph(f'Avançou em 21/11/2026 com o cadastro de EMPRESAS da Receita: <b>tipo</b> sai da natureza jurídica ({CAD.pct(CAD.PRIVADAS)} privadas, {CAD.milhar(CAD.COOPERATIVAS)} cooperativas, {CAD.TERCEIRO_SETOR} do terceiro setor, {CAD.PUBLICAS} públicas) e <b>escala</b> do porte e capital social ({CAD.pct(CAD.MICROEMPRESAS)} microempresas). Academia não aparece: universidade não se cadastra com CNAE de resíduo nem de comércio de usados — exigiria o Diretório de Grupos de Pesquisa do CNPq. Maturidade e impacto por iniciativa continuam fora: dependem de pesquisa primária', cel)],
    [Paragraph('6. Múltiplas fontes', cel), Paragraph('5 de 8+', cel_parcial), Paragraph('Integradas em 20/11/2026: CETESB (massa e IQR), SINISA (serviço público) e SINIR (cooperativas), que estavam bloqueadas pelo defeso eleitoral. Faltam FIESP/CIESP e academia, sem dado estruturado público', cel)],
    [Paragraph('7. Limpeza e padronização', cel), Paragraph('Feito', cel_feito), Paragraph('Filtro de ativas, normalização de município, categorização circular', cel)],
    [Paragraph('8. Georreferenciamento + Região Administrativa', cel), Paragraph('Feito', cel_feito), Paragraph('', cel)],
    [Paragraph('9. Construção do mapa (pontos, cores, filtros, camadas extras)', cel), Paragraph('Feito', cel_feito), Paragraph('Pontos, densidade, Hub Circular por RA com drill-down e filtros. O tema Contexto fechou em 21/11/2026 com as duas camadas que faltavam: densidade populacional, calculada da própria malha do IBGE, e polos industriais (pessoal ocupado na indústria de transformação por município, CEMPRE/IBGE 2024). Cada ponto abre com pictograma do tipo de atividade', cel)],
    [Paragraph('10. Análise estratégica', cel), Paragraph('Feito', cel_feito), Paragraph('Documento em separado + seções 6-7 deste documento', cel)],
    [Paragraph('11. Indicadores e KPIs', cel), Paragraph('Parcial', cel_parcial), Paragraph('Cobertura territorial, % por categoria, concentração regional e índice de maturidade de infraestrutura prontos. Atenção: o escopo pede maturidade DA INICIATIVA (ideia, piloto, operação), que é outra coisa e não existe em CNPJ/ANEEL; impacto estimado também não', cel)],
]
tbl_escopo = Table(status_escopo, colWidths=[6*cm, 2.3*cm, 8*cm])
tbl_escopo.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
]))
story.append(tbl_escopo)
SP_(8)

P('Reformulação pedida na reunião de 07/09/2026', h2)
P('Além dos 11 itens do escopo formal, a reunião de produto definiu uma reformulação em mapas '
  'temáticos, hoje entregue como uma aplicação única de cinco temas. O quadro abaixo é o estado '
  'real dessa reformulação:')

reuniao = [
    [Paragraph('O que foi pedido na reunião', cel_b), Paragraph('Status', cel_b), Paragraph('Observação', cel_b)],
    [Paragraph('<b>Mapa 1</b> — Hub Circular por Região Administrativa, com indicador de maturidade da regional', cel),
     Paragraph('Feito', cel_feito),
     Paragraph('Publicado, com drill-down até a empresa. A escada nomeada da reunião (básico / estruturado / circular) foi implementada como leitura composicional e é o padrão no nível município; a escala 0-4 por média municipal é o padrão no nível estado, porque a escada agregada por região volta a esconder o vazio interno.', cel)],
    [Paragraph('<b>Mapa 2</b> — Tratamento de resíduos com 5 camadas (coleta, triagem, orgânicos, tratamento, descontaminação)', cel),
     Paragraph('Feito', cel_feito),
     Paragraph('Tema próprio no app, com as 5 camadas pedidas e alternância entre pontos e densidade. Em 21/11/2026 ganhou duas camadas a mais, não pedidas na reunião mas exigidas pelo item 4 do escopo: logística reversa e remanufatura', cel)],
    [Paragraph('Camadas do Mapa 2 combináveis entre si', cel),
     Paragraph('Feito', cel_feito),
     Paragraph('Cada camada liga e desliga independentemente; o contador do painel acompanha a seleção em tempo real', cel)],
    [Paragraph('Sub-camada de materiais (metal, plástico, papel, vidro, orgânico, construção civil)', cel),
     Paragraph('Parcial', cel_parcial),
     Paragraph('Feito para metal e plástico, que têm CNAE próprio. Papel, vidro e construção civil caem todos no genérico 3839-4/99 e ficam num terceiro balde rotulado como tal — a fonte não permite separá-los. Precisaria de outra fonte para as 6 categorias pedidas.', cel)],
    [Paragraph('<b>Mapa 3</b> — Ciclo biológico (compostagem, biodigestão, biogás, biomassa, açúcar e álcool)', cel),
     Paragraph('Feito', cel_feito),
     Paragraph('Tema próprio, com o raio do círculo crescendo com a potência outorgada até 100 MW', cel)],
    [Paragraph('Cruzamento com IDH e população por região', cel),
     Paragraph('Feito', cel_feito),
     Paragraph('Tema "Contexto", com população (IBGE) e IDHM (Ipeadata/Atlas) nos 645 municípios. Ver a análise na seção 6.6', cel)],
    [Paragraph('Pesquisar alcance/raio de atendimento das empresas', cel),
     Paragraph('Não feito', cel_naofeito),
     Paragraph('Levantado na reunião como possibilidade exploratória, não como requisito. Não há fonte pública estruturada; exigiria pesquisa empresa a empresa.', cel)],
]
tbl_reuniao = Table(reuniao, colWidths=[5.4*cm, 2.4*cm, 8.5*cm])
tbl_reuniao.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA_CLARO]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
]))
story.append(tbl_reuniao)
SP_(8)
P('Em resumo: <b>os 3 mapas temáticos estão entregues</b>, mais o cruzamento socioeconômico e a '
  'escada nomeada. Resta um único ponto em aberto, e ele é de fonte e não de execução: a '
  '<b>sub-camada de materiais</b>, que o CNAE só comporta para metal e plástico.')

SP_(8)
P('Fontes liberadas depois do período eleitoral', h2)
P('As três fontes que estavam bloqueadas pelo defeso eleitoral (Lei 9.504/1997, art. 73 VI "b") '
  'foram integradas em <b>20/11/2026</b>. Elas medem o que a base de CNPJ não mede: a base de '
  'CNPJ mostra onde existe <b>empresa</b>; estas mostram o que o <b>município</b> faz e quanto '
  'resíduo de fato circula.')
P('— <b>CETESB — Inventário Estadual de Resíduos Sólidos Urbanos</b>, edição 2025, publicada em '
  '04/11/2026. Massa de RSU por município (t/dia), IQR do aterro em 2024 e 2025 e destino do '
  'resíduo. É <b>fiscalização</b>, não declaração: a nota sai de vistoria da própria CETESB. '
  'Cobertura de 645/645 municípios.', item)
P('— <b>SINISA</b> (Ministério das Cidades, sucessor do SNIS), ano-base 2024. Cobertura de coleta '
  'e de coleta seletiva, recuperação de material, massa per capita. É <b>declaração do '
  'município</b>: 616 dos 645 responderam.', item)
P('— <b>SINIR</b> (MMA), cadastro de novembro de 2026. 212 organizações de catadoras e catadores '
  'em 110 municípios, com coordenada, materiais comercializados, beneficiamento e participação em '
  'logística reversa. É <b>declaração da própria organização</b>.', item)

P('O que a integração revelou', h2)
P('O número que mais importa: a <b>recuperação mediana do estado é de 0,5% do resíduo '
  'coletado</b> (média 2,8%). E <b>337 municípios, 52,2% do estado, dispõem o resíduo fora do '
  'próprio território</b>. O problema de escala que o cruzamento com população já apontava '
  'aparece aqui medido em tonelada: a maior parte dos municípios não tem como tratar o que gera.')
P('A validação cruzada das três fontes (<font face="Courier">valida_fontes.py</font>) também '
  'mostrou onde o dado declarado não se sustenta, e isso mudou o que foi publicado:')
P('— Em <b>139 municípios (21,6%)</b> a massa per capita declarada ao SINISA diverge mais de 2× '
  'da medida pela CETESB. São José dos Campos declarou 12,43 kg/hab.dia contra 1,09 medido — mais '
  'de 11×. Coleta seletiva e recuperação devem ser lidas como o que o município diz.', item)
P('— O indicador de <b>disposição final inadequada do SINISA ficou fora do mapa</b>: em 33 '
  'municípios ele marca 50% ou mais de inadequação enquanto a CETESB dá ao mesmo aterro nota 8,0 '
  'ou mais. A hipótese de que fossem municípios que dispõem fora do território foi testada e não '
  'explica (70% deles contra 57% do grupo de controle). Sem explicação, não se publica.', item)
P('— Em <b>12 das 212</b> organizações do SINIR a massa declarada é implausível: uma cooperativa '
  'de 23 associados declara 80.000 t/mês, que seria 6,5% de todo o resíduo do estado. São quilos '
  'informados como toneladas. Excluídas essas, as cooperativas recebem <b>24.750 t/mês</b>, ou '
  '2,0% do RSU estadual — coerente com os 2,8% de recuperação do SINISA, e é essa coerência que '
  'dá confiança no restante.', item)
P('A extração da CETESB é conferida a cada execução contra o total que o próprio inventário '
  'declara (41.083,03 t/dia): a soma dos 645 municípios fecha em 41.017,31 t/dia, −0,16%. A '
  'conferência existe porque duas tentativas anteriores de ler o PDF fecharam 20% acima do '
  'oficial, puxando valores de um anexo vizinho de colunas quase idênticas.')

P('Próximos passos recomendados', h2)
P('— <b>Alinhar a nomenclatura do índice de maturidade</b> com a especialista: 5 classes numéricas '
  'ou os 3 níveis nomeados propostos na reunião (básico / estruturado / circular). O aplicativo '
  'oferece as duas escalas; falta a decisão de qual vale como oficial.', item)
P('— <b>Levar a divergência SINISA × CETESB aos municípios</b>. Os 139 municípios cuja massa '
  'declarada diverge mais de 2× da medida são uma lista acionável: ou o dado declarado está '
  'errado, ou há fluxo que a fiscalização não vê. Qualquer das duas respostas interessa ao '
  'programa.', item)
P('— <b>Usar os 535 municípios sem cooperativa cadastrada</b> (82,9% do estado) como recorte de '
  'política: é onde a inclusão de catadores prevista na Política Nacional de Resíduos Sólidos não '
  'tem agente organizado para acontecer.', item)
P('— Buscar contato direto com FIESP/CIESP e universidades (USP/Unicamp/Unesp/SENAC) para dados '
  'que não existem em formato aberto.', item)
P('— Desenhar e aplicar uma pesquisa primária (questionário) para obter tipo de organização, '
  'escala e estágio de maturidade — dados que nenhuma fonte administrativa aberta contém.', item)
P('— <b>Qualificar os polos industriais por setor.</b> A camada de polos industriais e a de '
  'densidade por km² entraram no tema Contexto em 21/11/2026 (pessoal ocupado na indústria, '
  'CEMPRE/IBGE, e área municipal). O passo seguinte é separar por ramo industrial, para cruzar '
  'o gerador de resíduo com a infraestrutura que o trataria — a tabela 9528 do SIDRA traz o '
  'recorte, mas sob sigilo estatístico em parte dos municípios.', item)
P('— <b>Obter o FLUXO de logística reversa.</b> A camada já está no mapa desde 21/11/2026, com '
  'CNAE próprio, e o SINIR acrescenta a participação declarada por organização. O que nenhuma '
  'fonte aberta traz é quanto material efetivamente circula: o módulo de logística reversa do '
  'MMA não publica, e é aí que a pesquisa primária teria o maior retorno.', item)

SP_(14)
linha()
P('Documento gerado automaticamente a partir da base georreferenciada do projeto. '
  'Acompanha os mapas publicados e o repositório de código.', rodape)

doc = SimpleDocTemplate(SAIDA, pagesize=A4, topMargin=1.8*cm, bottomMargin=1.6*cm,
                        leftMargin=2*cm, rightMargin=2*cm,
                        title='Mapa de Economia Circular SP — Documento Técnico Completo',
                        author='SENAC SP')
doc.build(story)
print(f'PDF gerado: {SAIDA}')
