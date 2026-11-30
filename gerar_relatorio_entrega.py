#!/usr/bin/env python3
"""Relatório de entrega para o cliente — o que foi feito, em linguagem não técnica.

Diferente do documento técnico completo (processo, pipeline, método), este é o
documento que vai por e-mail para quem encomendou o mapa: o que ele faz, como
usar, o que revela, de onde vêm os dados e o que ainda não é possível.

Todos os números são calculados na hora a partir dos mesmos módulos que geram o
mapa, para o relatório nunca divergir do que está publicado. As capturas de tela
vêm de capturas_documento.py.
"""
import csv
import math
import os
import statistics as st
import tempfile

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping

import dados_app
import maturidade as m
import ampliacao_numeros as AMP
import cadastro_numeros as CAD

# Fontes EMBUTIDAS no PDF. As base-14 (Helvetica) não são embutidas pelo reportlab:
# o leitor precisa ter uma substituta, e há leitores que não têm e mostram a página
# sem texto nenhum. Para um documento que vai por e-mail a terceiros, isso é risco.
_DIR_FONTES = '/System/Library/Fonts/Supplemental'
for _nome, _arq in [('Corpo', 'Arial.ttf'), ('Corpo-Negrito', 'Arial Bold.ttf'),
                    ('Corpo-Italico', 'Arial Italic.ttf'), ('Corpo-NegritoItalico', 'Arial Bold Italic.ttf')]:
    pdfmetrics.registerFont(TTFont(_nome, f'{_DIR_FONTES}/{_arq}'))
# liga <b> e <i> dentro de Paragraph às variantes certas
addMapping('Corpo', 0, 0, 'Corpo')
addMapping('Corpo', 1, 0, 'Corpo-Negrito')
addMapping('Corpo', 0, 1, 'Corpo-Italico')
addMapping('Corpo', 1, 1, 'Corpo-NegritoItalico')

SAIDA = 'relatorio_entrega_mapa_economia_circular.pdf'
# 29/11/2026: a capa dizia "revisado em 28/11/2026" enquanto a seção 5 passou a
# descrever o corte da divisão 95, feito em 29/11 — data de capa anterior à
# mudança que o documento relata é o tipo de incoerência que o leitor nota antes
# do conteúdo.
DATA = 'emitido em 27/09/2026, revisado em 29/11/2026'
URL_MAPA = 'https://helanmatos.github.io/mapa-economia-circular-sp/'
CAPTURAS = 'docs/capturas'

VERDE = colors.HexColor('#1B5E20')
VERDE_MED = colors.HexColor('#2E7D32')
VERDE_CLARO = colors.HexColor('#E8F5E9')
AMBAR_CLARO = colors.HexColor('#FFF8E1')
AMBAR_TXT = colors.HexColor('#7a5c1e')
CINZA = colors.HexColor('#5f6368')
CINZA_CLARO = colors.HexColor('#F4F6F4')
LINHA = colors.HexColor('#D9DED9')

LARGURA_UTIL = A4[0] - 4 * cm


# ---------------------------------------------------------------- números
def milhar(n):
    return f'{n:,}'.replace(',', '.')


def dec(v, casas=1):
    # formatado isolado: nunca encadear .replace numa frase inteira. Troca em duas
    # etapas para o separador de milhar (6,951.3 -> 6.951,3) não colidir com o decimal.
    return f'{v:,.{casas}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


D = dados_app.carrega()
A = D['maturidade']
N_PONTOS = len(D['pontos']['features'])
N_USINAS = sum(1 for f in D['pontos']['features'] if f['properties']['setor'] == 'energia')
N_EMPRESAS_MAPA = N_PONTOS - N_USINAS
N_EMPRESAS_BASE = N_EMPRESAS_MAPA + len(D['sem_coordenada'])

# "distribuidas pelos 645 municipios" sugeria presenca em todos; 64 nao tem nada.
import csv as _csv_rel
from enriquece import chave as _chave_rel
_mun_ini = set()
for _arq, _exige_coord in (('empresas_sp_circular_enriquecido.csv', True),
                           ('energia_biomassa_biogas_enriquecido.csv', False)):
    for _r in _csv_rel.DictReader(open(_arq, encoding='utf-8')):
        if not _exige_coord or _r.get('latitude'):
            _mun_ini.add(_chave_rel(_r['municipio']))
_malha_rel = {f['properties']['municipio_norm'] for f in A['geojson_mun']['features']}
N_MUN_COM_INICIATIVA = len(_mun_ini & _malha_rel)
# só a base de RESÍDUOS: a frase de abertura atribuía a ela os 581 municípios,
# que são resíduos + as 239 usinas da ANEEL juntos
_mun_res = {_chave_rel(_r['municipio'])
            for _r in _csv_rel.DictReader(
                open('empresas_sp_circular_enriquecido.csv', encoding='utf-8'))
            if _r.get('latitude')}
N_MUN_RESIDUOS = len(_mun_res & _malha_rel)
N_SEM_COORD = len(D['sem_coordenada'])
# as duas bases do mapa principal, contadas em separado: a frase de abertura
# misturava o total das duas com qualificadores que valiam só para a de resíduos
N_RESIDUOS_MAPA = sum(1 for f in D['pontos']['features']
                      if f['properties'].get('setor') == 'residuos')
N_AMPL_MAPA = sum(1 for f in D['pontos']['features']
                  if f['properties'].get('setor') == 'ampliacao')
N_REUSO_MAPA = len(D['pontos_reuso']['features'])
# Quantos pictogramas o mapa de fato usa. Contado das mesmas estruturas que o app
# desenha (icones.confere() valida que cada uma tem ícone), e não à mão: era "15"
# literal e ficou errado em 29/11/2026, quando a divisão 95 saiu do recorte e os
# quatro grupos de reparo deixaram de existir na interface.
N_TIPOS_ICONE = len(set(dados_app.CAMADAS) | set(dados_app.CICLOS)
                    | set(dados_app.REUSO_GRUPOS))
DIST = A['dist_municipal']
EST = A['dist_estagio']
# os três números que o mapa agora mostra na tela de abertura. Vêm de
# maturidade.apura(), a MESMA fonte que o app lê — se um dia divergirem, o
# relatório vai estar descrevendo uma tela que não existe
N_MUN_TOTAL = A['total_municipios']
N_MUN_COMPLETOS = DIST[4]
N_MUN_ZERO = DIST[0]
N_RA_TOTAL = len(A['servicos_por_ra'])
N_RA_3MAIS = sum(1 for n in A['servicos_por_ra'].values() if n >= 3)
# data-base do cadastro, lida do nome do arquivo como o app faz
import glob as _glob_rel, re as _re_rel
_cad_rel = sorted(_glob_rel.glob('cadastro_empresas_*.csv'))
_m_rel = _re_rel.search(r'(\d{4})(\d{2})(\d{2})', _cad_rel[-1]) if _cad_rel else None
DATA_BASE_TXT = (f'{_m_rel.group(3)}/{_m_rel.group(2)}/{_m_rel.group(1)}'
                 if _m_rel else 'a data do cadastro')
CAM = D['conta_camada']
MAT = D['conta_material']
CIC = D['conta_ciclo']
MW = round(sum(D['mw_ciclo'].values()), 1)
# PRECISÃO DOS PONTOS, contada no próprio dado que o mapa publica.
# 'aprox' deixou de ser booleano em 27/11/2026: virou o nível de precisão
# ('num' | 'rua' | 'cep'), porque dizer só "aproximado" juntava duas coisas
# diferentes — estar na rua certa sem o número e estar no centro do município.
# Ver precisao() em dados_app.py. As usinas da ANEEL ficam de fora: elas têm
# coordenada própria da fonte, não geocodificada.
import collections as _col_rel
_PREC = _col_rel.Counter(f['properties'].get('aprox', '')
                         for f in D['pontos']['features']
                         if f['properties'].get('setor') != 'energia')
N_PREC_NUM = _PREC['num']
N_PREC_MUN = _PREC['cep']    # centro do município (API de CEP)
N_PREC_AREA = _PREC['area']  # centro da área do CEP (Nominatim), mais fino
N_PREC_CEP = N_PREC_MUN + N_PREC_AREA
PCT_PREC_NUM = round(100 * N_PREC_NUM / N_EMPRESAS_MAPA)
PCT_PREC_CEP = round(100 * N_PREC_CEP / N_EMPRESAS_MAPA)
# Os dois números que o app passou a exibir no título do bloco de ressalvas.
# Formatados aqui com UMA casa, exatamente como lá, para que o relatório cite a
# tela e não uma versão arredondada dela.
_tot_prec_rel = sum(_PREC.values())
PCT_ENDERECO = f'{100 * (N_PREC_NUM + _PREC[""]) / _tot_prec_rel:.1f}'.replace('.', ',')
PCT_NO_MAPA = f'{100 * N_EMPRESAS_MAPA / (N_EMPRESAS_MAPA + N_SEM_COORD):.2f}'.replace('.', ',')
N_FORA_TOTAL = N_SEM_COORD
# os 2.591 da 2a passada e os 3.653 que ficaram com coordenada de CEP sao
# grandezas diferentes; a narrativa anterior misturava as duas. Fonte unica:
from stats_geocodificacao import apura as _apura_geo_rel
GEO_REL = _apura_geo_rel()
# os que ficam fora do mapa, separados por base: 2.597 − 2.591 dá os de
# resíduos, e o resto vem da ampliação. Somar os dois sem dizer fazia a conta
# publicada não fechar
N_FORA_RES = GEO_REL['sem_coord']
N_FORA_AMPL = N_FORA_TOTAL - N_FORA_RES

# estabelecimento != empresa (matriz e filial sao estabelecimentos distintos do
# mesmo CNPJ basico); e nem todo ponto de CEP tem a mesma precisao.
_LINHAS_REL = list(_csv_rel.DictReader(open('empresas_sp_circular_enriquecido.csv', encoding='utf-8')))
# a frase fala dos estabelecimentos NO MAPA, entao as empresas distintas tambem
N_EMPRESAS_DISTINTAS = len({_r['cnpj_basico'] for _r in _LINHAS_REL if _r['latitude']})
# O nome fantasia é apurado sobre a BASE INTEIRA do recorte vigente, não só
# sobre o CSV de resíduos. As duas frases que publicam este número falam de
# clicar em qualquer ponto de qualquer aba — o que inclui o tema Reuso —, e
# apurar só sobre resíduos dava 79% de um universo que é 40% da base. Sobre os
# 38.167 estabelecimentos são 74%.
PCT_SEM_FANTASIA = CAD.pct(CAD.SEM_FANTASIA, CAD.N_ESTABELECIMENTOS)
# POR QUE cada um dos que ficaram fora do mapa ficou fora. São dois motivos
# diferentes e a frase precisa separá-los: a maioria TEM coordenada de CEP, que
# foi descartada por cair fora do polígono do município declarado; uma minoria
# não tem coordenada em fonte nenhuma. Dizer "não foi localizado" para todos
# contradiz o parágrafo seguinte, que descreve justamente esse descarte.
import json as _json_rel
from shapely.geometry import Point as _Point_rel, shape as _shape_rel
_CEPS_REL = _json_rel.load(open('geo_cache/cep_coordenadas.json', encoding='utf-8'))
_POLS_REL = {_chave_rel(_f['properties']['nome']): _shape_rel(_f['geometry'])
             for _f in _json_rel.load(
                 open('geo_cache/municipios_sp_malha_com_ra.json', encoding='utf-8'))['features']}
_SEM_CEP_REL = []
for _x in D['sem_coordenada']:
    _d = _CEPS_REL.get((_x.get('cep') or '').replace('.', '').replace('-', ''))
    _SEM_CEP_REL.append(not (isinstance(_d, dict) and _d.get('lat')))
N_FORA_SEM_CEP = sum(_SEM_CEP_REL)
N_FORA_DESCARTADO = len(_SEM_CEP_REL) - N_FORA_SEM_CEP

# a escala de raio do ciclo biologico satura em 100 MW (ver gerar_app.py): acima
# disso as usinas saem do mesmo tamanho, entao "proporcional a potencia" nao vale.
_mws = [float(_r['potencia_outorgada_kw']) / 1000 for _r in
        _csv_rel.DictReader(open('energia_biomassa_biogas_enriquecido.csv', encoding='utf-8'))]
N_USINAS_GRANDES = sum(1 for _v in _mws if _v > 100)
MW_MAIOR = max(_mws)
CLASSES = A['classes_ra']
RAS_CL1 = sorted([r for r, c in CLASSES.items() if c['classe'] == 1])
RAS_CL2 = [r for r, c in CLASSES.items() if c['classe'] == 2]

_ctx = {r['cod_ibge']: r for r in csv.DictReader(open('contexto_municipios.csv', encoding='utf-8'))}
_L = []
for _f in A['geojson_mun']['features']:
    _c = _ctx.get(_f['properties']['codarea'])
    if _c and _c['idhm'] and _c['populacao']:
        _L.append((float(_c['idhm']), int(_c['populacao']), _f['properties']['nivel']))


def _pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return num / (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5


R_POP = _pearson([math.log10(x[1]) for x in _L], [x[2] for x in _L])
R_IDHM = _pearson([x[0] for x in _L], [x[2] for x in _L])
POP0 = int(st.median([x[1] for x in _L if x[2] == 0]))
POP4 = int(st.median([x[1] for x in _L if x[2] == 4]))
IDHM0 = st.mean([x[0] for x in _L if x[2] == 0])
IDHM4 = st.mean([x[0] for x in _L if x[2] == 4])

_bauru = next(f['properties'] for f in A['geojson_mun']['features']
              if f['properties']['nome'] == 'Bauru')

# ---------------------------------------------------------------- estilos
ss = getSampleStyleSheet()
h1 = ParagraphStyle('h1', parent=ss['Heading1'], fontName='Corpo-Negrito', fontSize=17,
                    leading=21, textColor=VERDE, spaceBefore=4, spaceAfter=10)
h2 = ParagraphStyle('h2', parent=ss['Heading2'], fontName='Corpo-Negrito', fontSize=12.5,
                    leading=16, textColor=VERDE_MED, spaceBefore=12, spaceAfter=5)
corpo = ParagraphStyle('corpo', parent=ss['Normal'], fontName='Corpo', fontSize=10.3,
                       leading=15.2, textColor=colors.HexColor('#222222'), spaceAfter=7)
item = ParagraphStyle('item', parent=corpo, leftIndent=13, firstLineIndent=-9, spaceAfter=4)
legenda = ParagraphStyle('legenda', parent=corpo, fontSize=8.8, leading=12.2, textColor=CINZA,
                         spaceBefore=4, spaceAfter=12)
cel = ParagraphStyle('cel', parent=corpo, fontSize=9.2, leading=12.4, spaceAfter=0)
cel_b = ParagraphStyle('cel_b', parent=cel, fontName='Corpo-Negrito', textColor=colors.white)
cel_ok = ParagraphStyle('cel_ok', parent=cel, fontName='Corpo-Negrito', textColor=VERDE_MED)
cel_parc = ParagraphStyle('cel_parc', parent=cel, fontName='Corpo-Negrito',
                          textColor=colors.HexColor('#B26A00'))
card_num = ParagraphStyle('card_num', parent=corpo, fontName='Corpo-Negrito', fontSize=20,
                          leading=23, textColor=VERDE, alignment=TA_CENTER, spaceAfter=0)
card_rot = ParagraphStyle('card_rot', parent=corpo, fontSize=8.6, leading=11, textColor=CINZA,
                          alignment=TA_CENTER, spaceAfter=0)
caixa = ParagraphStyle('caixa', parent=corpo, backColor=VERDE_CLARO, borderPadding=(9, 11, 9, 11),
                       spaceBefore=6, spaceAfter=12, leading=15.5)
alerta = ParagraphStyle('alerta', parent=corpo, backColor=AMBAR_CLARO, textColor=AMBAR_TXT,
                        borderPadding=(9, 11, 9, 11), spaceBefore=6, spaceAfter=12, fontSize=9.8,
                        leading=14.5)

story = []


def P(txt, estilo=corpo):
    story.append(Paragraph(txt, estilo))


def topico(txt):
    story.append(Paragraph('– ' + txt, item))


def espaco(h=8):
    story.append(Spacer(1, h))


_tmp = tempfile.mkdtemp()


# Teto de altura da figura. As capturas passaram de 1400x860 para 1400x1100 em
# 28/11/2026 (o painel não cabia mais a 860). Com a largura cheia, cada figura
# passaria a 13,4 cm de altura, e o KeepTogether abaixo empurraria a dupla
# figura+legenda para a página seguinte sempre que sobrasse menos que isso —
# três páginas a mais, cada uma com meia página em branco. Limitar a ALTURA e
# centralizar resolve sem encolher as capturas antigas, mais largas.
ALTURA_MAX_FIG = 11 * cm


def figura(arquivo, texto_legenda, largura=LARGURA_UTIL):
    """Embute a captura reduzida (a original tem 2800px; 1800 bastam para impressão)."""
    origem = os.path.join(CAPTURAS, arquivo)
    reduzida = os.path.join(_tmp, arquivo)
    im = PILImage.open(origem)
    im.thumbnail((1800, 1800))
    im.save(reduzida, 'JPEG', quality=82, optimize=True)
    w, h = im.size
    if largura * h / w > ALTURA_MAX_FIG:
        largura = ALTURA_MAX_FIG * w / h
    img = Image(reduzida, width=largura, height=largura * h / w)
    moldura = Table([[img]], colWidths=[largura])
    moldura.hAlign = 'CENTER'
    moldura.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 0.6, LINHA),
        ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(KeepTogether([moldura, Paragraph(texto_legenda, legenda)]))


def cards(itens):
    """Linha de números em destaque."""
    n = len(itens)
    celulas = [[Paragraph(num, card_num), Paragraph(rot, card_rot)] for num, rot in itens]
    t = Table([[c for c in celulas]], colWidths=[LARGURA_UTIL / n] * n)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), CINZA_CLARO),
        ('LINEBEFORE', (1, 0), (-1, -1), 3, colors.white),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
    ]))
    story.append(t)
    espaco(10)


def tabela(linhas, larguras, destaque_cab=True, zebra=True):
    t = Table(linhas, colWidths=larguras, repeatRows=1)
    estilo = [
        ('GRID', (0, 0), (-1, -1), 0.4, LINHA),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6), ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]
    if destaque_cab:
        estilo.append(('BACKGROUND', (0, 0), (-1, 0), VERDE_MED))
    if zebra:
        estilo.append(('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA_CLARO]))
    t.setStyle(TableStyle(estilo))
    story.append(t)
    espaco(10)


# ================================================================ 1. RESUMO
P('Em resumo', h1)
P(f'O <b>Mapa da Economia Circular do Estado de São Paulo</b> reúne, num único endereço na '
  f'internet, <b>{milhar(N_EMPRESAS_MAPA)} estabelecimentos</b> no mapa principal e '
  f'<b>{milhar(N_USINAS)} usinas</b> de energia a partir de biomassa e biogás, mais o tema de '
  f'reuso, com outros {milhar(N_REUSO_MAPA)}. O mapa principal junta duas bases: '
  f'{milhar(N_RESIDUOS_MAPA)} estabelecimentos de coleta, triagem, reciclagem, tratamento e '
  f'descontaminação de resíduos — matrizes e filiais, de {milhar(N_EMPRESAS_DISTINTAS)} empresas '
  f'distintas, presentes em {N_MUN_RESIDUOS} dos 645 municípios — e {milhar(N_AMPL_MAPA)} de '
  'logística reversa e remanufatura, acrescentados na correção de novembro. As 16 Regiões '
  'Administrativas do estado estão representadas.')
P('Mais do que localizar empresas, o mapa mede <b>o quanto cada lugar tem da cadeia completa</b> — '
  'coleta, reciclagem, tratamento e orgânicos — e permite enxergar onde ela se fecha, onde se '
  'interrompe e onde simplesmente não existe.')
cards([
    (milhar(N_EMPRESAS_MAPA + N_USINAS), 'iniciativas<br/>no mapa'),
    ('645', 'municípios<br/>analisados'),
    ('16', 'Regiões<br/>Administrativas'),
    ('5', 'temas de<br/>leitura'),
])
P(f'<b>Acesse:</b> <link href="{URL_MAPA}" color="#1B5E20"><u>{URL_MAPA}</u></link><br/>'
  'Funciona em qualquer navegador, no computador ou no celular, sem instalação e sem login.', caixa)

P('Os três achados principais', h2)
topico(f'<b>O vazio está dentro das regiões, não entre elas.</b> Todas as 16 regiões têm pelo menos '
       f'três dos quatro serviços em algum ponto do território — mas só {DIST[4]} dos 645 municípios '
       f'têm a cadeia completa, e {DIST[0]} não têm nenhum serviço registrado.')
topico(f'<b>O que prevê a infraestrutura é o tamanho do município, não a renda.</b> A presença de '
       f'serviços acompanha a <b>ordem de grandeza</b> da população muito mais de perto '
       f'(correlação de {dec(R_POP, 2)}) do que o IDH (correlação de {dec(R_IDHM, 2)}). O que '
       'separa os municípios não é ter 10 mil ou 12 mil habitantes, é ter 10 mil ou 100 mil. '
       'O desafio é de escala.')
topico('<b>Resíduos e energia ocupam geografias opostas.</b> A gestão de resíduos se concentra na '
       'Grande São Paulo; a energia de biomassa, no cinturão canavieiro do interior.')

story.append(PageBreak())

# ================================================================ 2. COMO USAR
P('Como navegar', h1)
P('O mapa é organizado em <b>cinco abas</b> no topo da tela. Cada uma responde a uma pergunta '
  'diferente, e a troca entre elas é instantânea, porque nada é recarregado. Ao sair do Hub '
  'Circular o mapa se reenquadra na região filtrada (ou no estado inteiro); ao voltar ao Hub, ele '
  'retoma a navegação onde você parou.')
tabela([
    [Paragraph('Aba', cel_b), Paragraph('Pergunta que responde', cel_b)],
    [Paragraph('<b>Hub Circular</b>', cel),
     Paragraph('Qual o nível de maturidade de cada região e de cada município?', cel)],
    [Paragraph('<b>Tratamento de resíduos</b>', cel),
     Paragraph('Onde estão as empresas de cada etapa da cadeia de resíduos?', cel)],
    [Paragraph('<b>Ciclo biológico</b>', cel),
     Paragraph('Onde estão a compostagem e a geração de energia a partir de resíduos orgânicos?', cel)],
    # 29/11/2026: a aba se chamava "Reuso e reparo" e a pergunta falava de oficina de
    # conserto. A divisão 95 (reparação) saiu do recorte por decisão de escopo, então a
    # aba virou "Reuso" e só tem comércio de usados — ver a seção 5.
    [Paragraph('<b>Reuso</b>', cel),
     Paragraph('Onde está o comércio de usados e de peças recuperadas?', cel)],
    [Paragraph('<b>Contexto</b>', cel),
     Paragraph('Como a infraestrutura circular se relaciona com população e desenvolvimento humano?', cel)],
], [4.3 * cm, LARGURA_UTIL - 4.3 * cm])
P('Recursos em todas as abas', h2)
topico('<b>Painel lateral</b> com legenda, filtros e números que se atualizam conforme a seleção. '
       'No celular ele começa recolhido e abre pelo botão no canto.')
topico(f'<b>Clique em qualquer ponto</b> para ver atividade e endereço do estabelecimento — e o '
       f'nome fantasia, quando existir: {PCT_SEM_FANTASIA} dos estabelecimentos não têm um '
       'registrado na Receita.')
topico('<b>Barra de escala</b> em quilômetros, no canto inferior esquerdo, e <b>indicação do norte</b> '
       'no canto superior direito.')
topico('<b>Mapa de localização</b> abaixo do norte, que mostra sempre o nível geográfico acima do que '
       'está na tela: o Brasil quando você vê o estado, o estado quando vê uma região, a região '
       'quando vê um município.')
topico('<b>Filtro por Região Administrativa</b> e alternância entre pontos e mapa de densidade, nas '
       'abas de Tratamento, Ciclo biológico e Reuso.')

story.append(PageBreak())

# ================================================================ 3. OS TEMAS
P('1. Hub Circular — maturidade por região', h1)
P('É o mapa estratégico, e a porta de entrada. O estado aparece dividido nas 16 Regiões '
  'Administrativas, coloridas pelo seu nível de maturidade. <b>Clicando numa região, ela se abre '
  'nos seus municípios; clicando num município, aparecem os estabelecimentos um a um.</b> Uma '
  'trilha no painel mostra onde você está e permite voltar a qualquer nível.')
figura('01_hub_estado.jpg',
       'Visão do estado. A cor de cada região é a média dos seus municípios; as listras diagonais '
       'indicam regiões com muitos municípios sem nenhum serviço. No canto superior direito, o '
       'mapa de localização mostra o estado dentro do Brasil.')
P('Duas formas de medir maturidade', h2)
P('O mapa usa duas escalas, e troca entre elas automaticamente conforme o nível de navegação:')
topico('<b>No município</b>, a escada proposta na reunião de 07/09: <b>básico</b> (coleta e '
       'reciclagem), <b>estruturado</b> (mais tratamento) e <b>circular</b> (mais orgânicos). Ela '
       'olha <i>quais</i> serviços existem, não quantos — e por isso separa quem tem a base da '
       'cadeia de quem tem serviços soltos, que o mapa chama de <b>incipiente</b>.')
topico('<b>Na região</b>, a média dos seus municípios, de 0 a 4. Aplicada a uma região inteira, a '
       'escada mediria apenas se o serviço existe "em algum lugar", e esconderia o vazio interno.')
figura('02_hub_regiao.jpg',
       'A 9ª Região de Araçatuba aberta nos seus municípios. Pela escada, a região inteira seria '
       '"circular", porque tem os quatro serviços em algum ponto. Aberta, ela revela municípios '
       'sem nenhum serviço (vermelho) ao lado da sede regional (verde-escuro). É por isso que a '
       'região é medida pela média, e o município pela escada.')
figura('03_hub_municipio.jpg',
       f'O município de Bauru, com cada estabelecimento marcado e colorido pela sua atividade. '
       f'Bauru tem {_bauru["total_iniciativas"]} estabelecimentos no total — {_bauru["coleta"]} de '
       f'coleta, {_bauru["reciclagem"]} de reciclagem e {_bauru["tratamento"]} de '
       f'tratamento/disposição — mas nenhum de compostagem com sede no município, e por isso '
       f'aparece como "{_bauru["estagio"]}" em vez de completo: falta {_bauru["faltando"].lower()}. '
       f'Isso não significa que não haja compostagem em Bauru; ver "Limites que é importante '
       f'conhecer".')

story.append(PageBreak())
P('2. Tratamento de resíduos — as etapas da cadeia', h1)
P('Mostra onde está cada etapa da cadeia de resíduos. As cinco camadas pedidas na reunião — '
  'coleta, triagem, orgânicos, tratamento e descontaminação — podem ser <b>ligadas e desligadas '
  'independentemente e vistas em conjunto</b>: dá para cruzar coleta com triagem, ou isolar só a '
  'descontaminação. Em 21/11/2026 entraram outras duas, exigidas pelo item 4 do escopo e não '
  'pedidas na reunião: <b>logística reversa</b> e <b>remanufatura</b>.')
tabela([
    [Paragraph('Camada', cel_b), Paragraph('Pontos no mapa', cel_b)],
    [Paragraph('Coleta e movimentação', cel), Paragraph(milhar(CAM['coleta']), cel)],
    [Paragraph('Triagem e recuperação', cel), Paragraph(milhar(CAM['triagem']), cel)],
    [Paragraph('Orgânicos (compostagem e usinas de energia)', cel), Paragraph(milhar(CAM['organicos']), cel)],
    [Paragraph('Tratamento e disposição final', cel), Paragraph(milhar(CAM['tratamento']), cel)],
    [Paragraph('Descontaminação', cel), Paragraph(milhar(CAM['descontaminacao']), cel)],
], [LARGURA_UTIL - 4.2 * cm, 4.2 * cm])
P(f'A linha de <b>orgânicos</b> soma duas fontes: {milhar(CAM["organicos"] - N_USINAS)} usinas de compostagem do cadastro da Receita e as {milhar(N_USINAS)} usinas de energia da ANEEL. As demais '
  'linhas são só estabelecimentos do cadastro.')
P(f'Dentro de <b>triagem e recuperação</b> há o filtro por material recuperado: '
  f'<b>metal</b> ({milhar(MAT["metal"])}), <b>plástico</b> ({milhar(MAT["plastico"])}) e um terceiro '
  f'grupo com papel, vidro, construção civil e outros ({milhar(MAT["outros"])}). O mapa também pode '
  f'colorir os pontos pelas <b>categorias circulares da ISO 59000</b>.')
figura('04_tratamento.jpg',
       'As camadas de coleta, triagem, orgânicos, tratamento e descontaminação ligadas. O número '
       'de estabelecimentos visíveis no painel acompanha cada combinação escolhida.')

story.append(PageBreak())
P('3. Ciclo biológico — compostagem, biogás e biomassa', h1)
P(f'Reúne as {milhar(sum(CIC.values()))} unidades do ciclo orgânico: {milhar(CIC["compostagem"])} '
  f'usinas de compostagem, {milhar(CIC["biogas"])} de biogás e {milhar(CIC["biomassa"])} de '
  f'biomassa energética, somando <b>{dec(MW)} MW</b> de potência. O tamanho de cada círculo '
  f'cresce com a potência da usina — uma de 300 MW e uma de 0,5 MW não podem ter o mesmo peso '
  f'visual —, até 100 MW, faixa em que a escala satura: acima disso as usinas aparecem do mesmo '
  f'tamanho. São {N_USINAS_GRANDES}, a maior delas de {dec(MW_MAIOR)} MW.')
figura('05_ciclo.jpg',
       'A biomassa (amarelo) se concentra no cinturão canavieiro do interior — quase toda a '
       'potência vem de bagaço de cana. O biogás (verde-azulado) aparece em torno dos aterros '
       'da Grande São Paulo.')

story.append(PageBreak())
P('4. Contexto — população e desenvolvimento humano', h1)
P('Cruza a maturidade circular com a <b>população</b> (IBGE) e o <b>IDH municipal</b> (Atlas do '
  'Desenvolvimento Humano), atendendo ao pedido da reunião de relacionar o vazio circular com '
  'indicadores sociais. Passando o mouse sobre um município, aparecem os dois dados junto com o '
  'estágio da cadeia ali.')
figura('06_contexto.jpg',
       'IDH municipal. O sudoeste do estado concentra os índices mais baixos: a 16ª Itapeva '
       '(IDHM médio 0,695) e, logo atrás, a 2Aª Registro / Vale do Ribeira (0,703) — as outras '
       '14 regiões ficam todas acima de 0,733. A reunião antecipou Registro; o dado mostra que '
       'Itapeva, ao lado dela, está ainda abaixo.')

story.append(PageBreak())

P('Resíduo medido, não só empresa cadastrada', h2)
P('O mesmo tema passou a trazer, no mesmo seletor, as três fontes oficiais liberadas depois do '
  'período eleitoral. A diferença em relação ao resto do mapa é de natureza: até aqui o mapa '
  'mostrava <b>onde existe empresa</b>; estas camadas mostram <b>quanto resíduo existe e o que o '
  'município faz com ele</b>.')
figura('07_rsu.jpg',
       'Massa de resíduo urbano por município, do Inventário da CETESB. São 41.017 t/dia no '
       'estado, das quais 11.553 só na capital. A escala é logarítmica porque a distribuição vai '
       'de 0,5 t/dia em Borá a 11.553 em São Paulo.')
figura('08_seletiva.jpg',
       'Cobertura de coleta seletiva declarada ao SINISA. 269 municípios declaram cobertura zero. '
       'É declaração do município, não medição — e em 139 municípios a massa que eles declaram '
       'diverge mais de duas vezes da que a CETESB mede.')
figura('09_cooperativas.jpg',
       'Organizações de catadoras e catadores do SINIR: 212 em 110 municípios, com o raio do '
       'ponto proporcional ao número de associados. Os outros 535 municípios do estado não têm '
       'nenhuma cadastrada.')

figura('11_industria.jpg',
       f'Polos industriais: pessoal ocupado na indústria de transformação por município, do '
       f'Cadastro Central de Empresas do IBGE (2024). São 2.722.640 postos em 174.121 unidades '
       f'locais. É a camada para ler contra a infraestrutura circular — onde há indústria há '
       f'geração de resíduo em escala e demanda por material recuperado. Os 24 municípios em '
       f'cinza estão sob sigilo estatístico, que não é ausência de indústria.')

story.append(PageBreak())

# ==================================================================== 5. REUSO
# REESCRITA EM 29/11/2026. O título era "5. Reuso e reparo — o tema que faltava"
# e a seção descrevia uma camada de 58.647 pontos em cinco grupos, com oficina de
# conserto dentro. O cliente leu esta seção e perguntou: "parece empresas de
# manutenção, isso faz parte do solicitado como reuso?". A resposta medida é não
# — o escopo pede "reuso" cinco vezes e nunca menciona reparo —, então a divisão
# 95 saiu do recorte e a camada ficou com o comércio de usados.
#
# Daí as três exigências desta seção: título que corresponda ao conteúdo, a
# explicação do corte vinda de AMP.paragrafo_corte_reparo() (fonte única dos
# quatro documentos, em vez de cada um reescrever a sua versão) e a declaração
# explícita de que a camada não entra em número publicado nenhum.
P('5. Reuso — a categoria, e por que o reparo saiu', h1)
P('Até 21/11/2026 este relatório afirmava que reuso, remanufatura e logística reversa não '
  'apareciam no mapa porque não teriam CNAE próprio na Receita Federal. A afirmação foi '
  'conferida contra a tabela oficial de CNAEs e não se sustenta: as três têm código próprio. O '
  'que havia era um recorte de 10 códigos que cobria apenas a cadeia de resíduo sólido.')
P(f'Ampliada a lista para {AMP.N_CNAES} CNAEs, as três somam '
  f'<b>{AMP.milhar(AMP.TOTAL)} estabelecimentos</b> em São Paulo: '
  f'{AMP.milhar(AMP.LOGISTICA_REVERSA)} de logística reversa, '
  f'{AMP.milhar(AMP.REMANUFATURA)} de remanufatura e {AMP.milhar(AMP.REUSO)} de reuso.')
P(AMP.paragrafo_criterio())
P('O corte do reparo', h2)
P(AMP.paragrafo_corte_reparo())
figura('10_reuso.jpg',
       'O tema <b>como era até 29/11/2026</b>, antes do corte: os cinco grupos do painel e a '
       'contagem que aparece nele são o estado anterior, e é exatamente o que esta seção explica '
       'ter saído. Hoje o tema se chama Reuso e tem um grupo só, '
       f'“{list(dados_app.REUSO_GRUPOS.values())[0]["nome"]}”, com '
       f'{milhar(N_REUSO_MAPA)} pontos no mapa.')
P(f'<b>A camada de reuso não entra em nenhuma contagem do mapa nem no índice de maturidade.</b> '
  f'Os {milhar(N_EMPRESAS_MAPA + N_USINAS)} pontos do mapa principal, as contagens por região e '
  f'por município e o índice de maturidade são todos da cadeia de resíduo sólido; os '
  f'{milhar(N_REUSO_MAPA)} pontos de reuso são contados sempre à parte, em tema próprio que '
  f'<b>vem desligado</b> — os pontos só são baixados quando alguém abre a aba. Quem olhar o mapa '
  f'sem tocar em nada não vê um único ponto desta camada. Há uma exceção, e ela está declarada '
  f'onde acontece: o perfil cadastral da seção 6 descreve a base inteira, com a camada dentro.',
  caixa)
P('Entraram também setores que a PNRS (Lei 12.305/2010) nomeia explicitamente e que o '
  f'recorte antigo não alcançava: <b>{"</b> e <b>".join(AMP.SETORES_PNRS_RECUPERADOS)}</b> — '
  'eletroeletrônicos esteve nessa lista até 29/11/2026 e saiu com a divisão 95, pelo motivo '
  'descrito acima.')
P(AMP.paragrafo_exclusao())

story.append(PageBreak())

# ============================================================ 6. TIPO E PORTE
P('6. Quem são essas organizações', h1)
P('O item 5 do escopo pede classificar as iniciativas por tipo (pública, privada, ONG, academia) '
  'e por escala. Isso ficou em branco até 21/11/2026 porque a base de estabelecimentos da Receita '
  'não traz essa informação — ela está no arquivo de EMPRESAS, que é outro arquivo, indexado pelos '
  'oito primeiros dígitos do CNPJ.')
# Todo o bloco cadastral desta seção vem de cadastro_numeros (CAD), apurado
# sobre o recorte VIGENTE do mapa. Até 30/11/2026 estes números eram lidos do
# cadastro inteiro — a extração de 83.338 empresas, com a divisão 95 de reparo
# ainda dentro — e publicados como se fossem o perfil da base, que tem outro
# tamanho. Nenhuma cifra cadastral volta a ser escrita à mão aqui.
P(f'O universo desta seção são as <b>{CAD.milhar(CAD.N_EMPRESAS)} empresas</b> por trás dos '
  f'{CAD.milhar(CAD.N_ESTABELECIMENTOS)} estabelecimentos do mapa — a base inteira, <b>com a '
  f'camada de reuso dentro</b>. É o único lugar deste relatório em que ela entra numa conta: '
  f'{CAD.milhar(CAD.SO_REUSO)} dessas empresas aparecem aqui só por causa dela. Sem a camada o '
  f'universo seria de {CAD.milhar(CAD.N_EMPRESAS_SEM_REUSO)} empresas, e um número abaixo mudaria '
  f'de verdade: a fatia de microempresas cairia de {CAD.pct(CAD.MICROEMPRESAS)} para '
  f'{CAD.pct(CAD.MICRO_SEM_REUSO, CAD.N_EMPRESAS_SEM_REUSO)}, porque o comércio de usados é ainda '
  f'mais micro do que a cadeia de resíduo.')
P(CAD.paragrafo_tipo_porte())
figura('12_tipo.jpg',
       'O mapa colorido por tipo de organização. O cinza-azulado é a empresa privada, que domina; '
       'o rosa destaca as cooperativas, que é o que interessa enxergar.')
# No recorte vigente a heurística de razão social não encontra NENHUMA academia.
# Antes encontrava um único achado, e falso positivo — era um CNAE 9529105
# (reparação de bicicletas), que saiu no corte de 29/11/2026. Zero achado
# REFORÇA a limitação de fonte; não é perda de resultado.
P(f'<b>Academia não aparece, e isso é limitação de fonte, não achado.</b> '
  f'{CAD.paragrafo_academia()}')
# "poltrona para reparo de mobiliário" e "15 tipos" descreviam o mapa de antes do
# corte de 29/11/2026: o ícone de mobiliário continua definido em icones.py, mas
# nenhuma categoria do mapa o usa mais. O número de tipos passa a ser contado das
# próprias estruturas que o app desenha, para não envelhecer de novo.
P(f'<b>Cada ponto abre com um pictograma do que a iniciativa faz</b> — caminhão para coleta, '
  f'funil para triagem, meia-volta para logística reversa, etiqueta de preço para comércio de '
  f'usados. São um ícone para cada um dos {N_TIPOS_ICONE} tipos do mapa, na mesma cor que a '
  f'categoria tem na legenda, e aparecem também nas listas de camadas: um pictograma que só '
  f'existe no popup é decoração, porque ninguém aprendeu o que ele significa.')
# "Cerca de 300" é a ESTIMATIVA do exercício que descartou o logo real (quantos
# estabelecimentos sobrariam com domínio de e-mail próprio e aproveitável), não
# uma apuração da base — por isso tem nome próprio e fica explícito no texto.
# NÃO recalcule o percentual sobre a base de hoje. O funil inteiro foi medido em
# 21/11/2026 sobre os 84.194 pontos de então, e 300 é o que sobrava DELES — 0,4%,
# como o README registra. Dividir os mesmos 300 pelos 38.167 atuais publicaria
# 0,8% para a mesma medição e faria este relatório discordar do README sobre um
# número que os dois tiram do mesmo exercício. A estimativa fica datada contra a
# base em que foi feita, e sem percentual recalculado.
_EST_LOGO_APROVEITAVEL = 300
_PONTOS_NA_MEDICAO_LOGO = 84_194
P('A alternativa — exibir o <b>logo real</b> de cada empresa — foi medida e descartada. A base não '
  'tem site nem logo, e a única ponte seria o domínio do e-mail. Essa ponte não se sustenta. '
  + CAD.paragrafo_email_contador() +
  f' Depois de todos os filtros possíveis sobrariam cerca de {_EST_LOGO_APROVEITAVEL} pins com '
  f'logo — estimativa de 21/11/2026, sobre os {milhar(_PONTOS_NA_MEDICAO_LOGO)} pontos que a '
  f'extração tinha então — e um em cada três mostraria a empresa errada. Logo errado no pin de '
  f'uma empresa é erro de dado.')
P(f'A razão social resolve de passagem o maior buraco do popup: o nome fantasia está vazio '
  f'em {PCT_SEM_FANTASIA} dos estabelecimentos, e esses pontos abriam sem identificação '
  f'nenhuma. A razão social está preenchida em '
  f'{CAD.pct(CAD.RAZAO_SOCIAL_PREENCHIDA, CAD.N_ESTABELECIMENTOS)} da base.')
P(f'<b>Uma ressalva de privacidade.</b> {CAD.paragrafo_cpf()}')

story.append(PageBreak())

# ================================================================ 4. REUNIÃO
P('O que foi pedido e o que foi entregue', h1)
P('A reunião de produto de 07/09/2026 propôs reorganizar o mapa em três temas, com um cruzamento '
  'socioeconômico. O quadro abaixo mostra a situação de cada pedido.')
tabela([
    [Paragraph('Pedido da reunião', cel_b), Paragraph('Situação', cel_b), Paragraph('Observação', cel_b)],
    [Paragraph('Mapa 1 — Hub Circular por região, com índice de maturidade', cel),
     Paragraph('Entregue', cel_ok),
     Paragraph('Com navegação até o estabelecimento e a escada básico / estruturado / circular', cel)],
    [Paragraph('Mapa 2 — Tratamento de resíduos em cinco camadas', cel),
     Paragraph('Entregue', cel_ok), Paragraph('Coleta, triagem, orgânicos, tratamento, descontaminação — mais logística reversa e remanufatura, acrescentadas em 21/11/2026', cel)],
    [Paragraph('Camadas combináveis entre si', cel),
     Paragraph('Entregue', cel_ok), Paragraph('Cada camada liga e desliga de forma independente', cel)],
    [Paragraph('Sub-camada de materiais', cel),
     Paragraph('Parcial', cel_parc),
     Paragraph('Metal e plástico separados. Papel, vidro e construção civil ficam juntos — ver limites', cel)],
    [Paragraph('Mapa 3 — Ciclo biológico', cel),
     Paragraph('Entregue', cel_ok), Paragraph('Com o tamanho crescendo com a potência de cada usina (escala satura em 100 MW)', cel)],
    [Paragraph('Cruzamento com IDH e população', cel),
     Paragraph('Entregue', cel_ok), Paragraph('Nos 645 municípios, com a análise na próxima seção', cel)],
    [Paragraph('Reduzir a poluição visual dos pontos', cel),
     Paragraph('Entregue', cel_ok),
     Paragraph('A visão inicial é por região; os pontos só aparecem ao descer até o município', cel)],
], [5.6 * cm, 2.2 * cm, LARGURA_UTIL - 7.8 * cm])

# ================================================================ 5. ACHADOS
story.append(PageBreak())
P('O que o mapa revela', h1)
P('O vazio está dentro das regiões', h2)
P(f'Olhando região por região, o estado parece bem servido: todas as 16 têm pelo menos três dos '
  f'quatro serviços em algum ponto do seu território. Descendo ao município, o quadro muda. '
  f'Apenas <b>{DIST[4]} municípios</b> têm a cadeia completa, e <b>{DIST[0]}</b> não têm nenhum dos '
  f'quatro serviços registrados. Pela escada: {EST["circular"]} circulares, {EST["estruturado"]} '
  f'estruturados, {EST["basico"]} básicos, <b>{EST["incipiente"]} incipientes</b> — que têm algum '
  f'serviço mas não fecham nem coleta e reciclagem — e {EST["sem"]} sem infraestrutura.')
P('A infraestrutura existe; o que falta é <b>distância curta até ela</b>. Isso muda o tipo de '
  'política que faz sentido.')

P('O desafio é de escala, não de renda', h2)
P(f'A hipótese levantada na reunião era que o vazio circular acompanharia o IDH baixo. Os dados '
  f'confirmam a direção, mas não a força. A população mediana salta de <b>{milhar(POP0)}</b> '
  f'habitantes nos municípios sem nenhum serviço para <b>{milhar(POP4)}</b> nos que têm os quatro, '
  f'enquanto o IDH médio mal se move ({dec(IDHM0, 3)} contra {dec(IDHM4, 3)}).')
P('Na prática: um município de 4 mil habitantes não sustenta sozinho um aterro licenciado ou uma '
  'usina de triagem, por mais que tenha renda. Somado ao achado anterior, isso aponta para '
  '<b>consórcios intermunicipais, transbordo e escala compartilhada</b> como o caminho mais '
  'promissor — mais do que instalar estrutura nova em cada município.', caixa)

P('Resíduos e energia em geografias opostas', h2)
P('A gestão de resíduos se concentra na Grande São Paulo e no eixo Campinas–Sorocaba, seguindo '
  'a urbanização. A energia de biomassa se concentra no interior agrícola. Nenhuma política única '
  'serve igualmente bem aos dois padrões.')

story.append(PageBreak())

# ================================================================ 6. DADOS
P('De onde vêm os dados', h1)
tabela([
    [Paragraph('Fonte', cel_b), Paragraph('O que fornece', cel_b), Paragraph('Referência', cel_b)],
    [Paragraph('Receita Federal — Dados Abertos do CNPJ', cel),
     Paragraph('Empresas ativas de resíduos em SP, por atividade econômica (CNAE)', cel),
     Paragraph('setembro/2026', cel)],
    [Paragraph('ANEEL — Sistema de Informações de Geração', cel),
     Paragraph('Usinas de biogás e biomassa em operação, com localização oficial', cel),
     Paragraph('julho/2026', cel)],
    [Paragraph('IBGE', cel),
     Paragraph('Limites dos municípios e estimativa de população', cel), Paragraph('2026', cel)],
    [Paragraph('Atlas do Desenvolvimento Humano (via Ipeadata)', cel),
     Paragraph('IDH municipal', cel), Paragraph('2010', cel)],
    [Paragraph('CETESB — Inventário Estadual de Resíduos Sólidos', cel),
     Paragraph('Massa de resíduo por município (t/dia), nota do aterro (IQR) e destino', cel),
     Paragraph('edição 2025', cel)],
    [Paragraph('SINISA — Ministério das Cidades', cel),
     Paragraph('Cobertura de coleta, coleta seletiva e recuperação de material', cel),
     Paragraph('ano-base 2024', cel)],
    [Paragraph('SINIR — Ministério do Meio Ambiente', cel),
     Paragraph('Organizações de catadoras e catadores', cel),
     Paragraph('novembro/2026', cel)],
], [5.3 * cm, LARGURA_UTIL - 7.9 * cm, 2.6 * cm])
P('As três últimas estavam indisponíveis durante o período eleitoral e foram incorporadas em '
  '20 de novembro de 2026.')
P('Qualidade da localização', h2)
P(f'Dos {milhar(N_EMPRESAS_BASE)} estabelecimentos das duas bases do mapa principal, '
  f'<b>{milhar(N_EMPRESAS_MAPA)} estão posicionados</b>. Dos {N_SEM_COORD} restantes, '
  f'{N_FORA_DESCARTADO} tinham coordenada de CEP, mas ela foi descartada por cair fora do limite '
  f'do município declarado; '
  + ('o último não tem ' if N_FORA_SEM_CEP == 1 else f'os outros {N_FORA_SEM_CEP} não têm ')
  + 'coordenada em fonte nenhuma. '
  'Preferiu-se não posicionar a deixar um ponto no lugar errado, e o mapa lista um a um quais '
  'são, com CNPJ e endereço.')
_p1_end = GEO_REL['primeira_passada'] - GEO_REL['status'].get('cep_aproximado', 0)
P(f'Chegar a esse resultado exigiu duas etapas na base de resíduos. A primeira resolveu '
  f'{milhar(GEO_REL["primeira_passada"])} registros no OpenStreetMap — '
  f'{milhar(_p1_end)} pelo endereço e {milhar(GEO_REL["status"].get("cep_aproximado", 0))} só '
  f'pelo CEP, que é o terceiro recurso dessa mesma etapa. '
  f'O OpenStreetMap mapeia mal as ruas de cidades pequenas: a taxa de falha foi '
  f'bem maior no interior do que na Grande São Paulo. Os {milhar(GEO_REL["faltou_apos_primeira"])} '
  f'que sobraram foram para a segunda etapa, que os localizou pelo CEP e recuperou '
  f'{milhar(GEO_REL["segunda_passada"])} deles — <b>cada coordenada foi conferida contra o limite '
  'do município declarado</b>, descartando as que caíam fora dele. Os estabelecimentos de '
  'logística reversa e remanufatura, acrescentados em novembro, passaram pela mesma consulta por '
  'endereço em 26 e 27 de novembro.')
P(f'Hoje o mapa principal está assim: <b>{milhar(N_PREC_NUM)} pontos ({PCT_PREC_NUM}%) no '
  f'endereço</b>, achados rua e número no OpenStreetMap, e <b>{milhar(N_PREC_CEP)} '
  f'({PCT_PREC_CEP}%) posicionados só pelo CEP</b>, que é o que resta quando o endereço não é '
  f'encontrado. Destes últimos, {milhar(N_PREC_AREA)} caem no centro da área que o '
  f'OpenStreetMap conhece para aquele CEP e {milhar(N_PREC_MUN)} no centro do município.')
P('<b>Ponto de CEP não é ponto de rua.</b> Até 26/11/2026 este relatório dizia que esses pontos '
  'tinham precisão de logradouro. Não têm: a base de CEPs devolve o centro do município para '
  'quase todo CEP — 45.264 CEPs consultados caem em 880 coordenadas, e os 12.025 CEPs da capital '
  'devolvem todos a Praça da Sé. A validação original não pegava isso porque só conferia se o '
  'ponto caía dentro do município, o que um centroide sempre satisfaz. Ao clicar, o popup diz em '
  'qual dos casos cada ponto está. Nada disso afeta contagem por município, região ou índice de '
  'maturidade: esses vêm do município declarado no CNPJ, não da coordenada.', alerta)

# ================================================================ 7. LIMITES
P('Limites que é importante conhecer', h1)
P('Estes limites vêm das fontes de dados disponíveis, não da construção do mapa. Conhecê-los evita '
  'leituras equivocadas — especialmente em apresentações públicas.', alerta)
P('O mapa mostra onde a empresa tem sede, não onde o serviço é prestado', h2)
P('A base é o cadastro de empresas da Receita Federal. Um município aparece sem determinado '
  'serviço quando nenhuma empresa desse tipo tem <b>sede</b> nele — o que não quer dizer que ele '
  f'não seja atendido. É o caso de <b>Bauru</b>: com {_bauru["total_iniciativas"]} estabelecimentos, '
  f'aparece como "{_bauru["estagio"]}" só porque nenhuma empresa de compostagem está registrada lá, '
  'mas o serviço pode ser operado pela prefeitura ou por uma empresa de outra cidade. Da mesma '
  'forma, serviços públicos e informais não aparecem.')
P('Reuso, remanufatura e logística reversa: atividade declarada, não fluxo de material', h2)
P('As três <b>têm</b> CNAE próprio e estão no mapa — ver a seção 5 deste relatório. Até 21/11/2026 '
  'este documento afirmava o contrário, que elas não existiam no cadastro e por isso apareciam '
  'com zero; era um limite do recorte de dez CNAEs, não da fonte. O limite verdadeiro é outro: o '
  'CNAE diz a atividade registrada do estabelecimento, não quanto material efetivamente circula '
  'por ele. Para logística reversa, o SINIR traz participação declarada por organização, e o '
  'módulo de logística reversa do MMA ainda não publica o fluxo.')
P('Papel, vidro e construção civil não se separam', h2)
P('Só metal e plástico têm código de atividade próprio. Os demais materiais caem num código '
  'genérico e não podem ser distinguidos por esta fonte.')
P('O IDH municipal mais recente é de 2010', h2)
P('Não por escolha: é o dado municipal mais recente que existe. Depois do Censo 2010, o índice '
  'passou a ser calculado com uma pesquisa que só tem representatividade estadual, e a versão com '
  'o Censo 2022 ainda não foi publicada.')
P('Fontes do governo liberadas depois do período eleitoral', h2)
P('CETESB, SNIS (hoje SINISA) e o cadastro de cooperativas de catadores (SINIR) estavam fora do ar '
  'por força do período eleitoral. Em <b>20/11/2026</b> as três foram integradas ao mapa, no tema '
  'Contexto: massa de resíduo e qualidade do aterro pela CETESB, cobertura de coleta seletiva e '
  'recuperação de material pelo SINISA, e as 212 organizações de catadoras e catadores pelo '
  'SINIR, estas também como pontos no mapa.')
P('O achado que elas trouxeram: a <b>recuperação mediana do estado é de 0,5% do resíduo '
  'coletado</b>, e <b>337 municípios (52,2%) dispõem o resíduo fora do próprio território</b>. '
  'O problema de escala que o cruzamento com população apontava aparece agora medido em tonelada.')
P('Uma ressalva importante de leitura: a CETESB é fiscalização e o SINISA é declaração do próprio '
  'município. Em 139 municípios (21,6%) a massa declarada ao SINISA diverge mais de duas vezes da '
  'medida pela CETESB — São José dos Campos declarou 12,43 kg por habitante/dia contra 1,09 '
  'medido. Onde há divergência, o mapa mostra as duas e diz de onde cada número vem.')

# ================================================================ 8. PRÓXIMOS
P('Preparação para a apresentação em evento', h1)
P('Em 28/11/2026 o mapa foi revisto com uma pergunta específica: o que precisa mudar para '
  'que ele seja entendido por quem o vê pela primeira vez — projetado num telão, ou aberto '
  'no celular durante o evento. A revisão correu em seis frentes (leitura à distância, '
  'primeiro uso por quem não conhece o tema, substituição do storymap, produtos de dados, '
  'mecânica de interface e fidelidade ao escopo) e cada achado foi conferido contra o código '
  'e contra os dados antes de entrar nesta lista.')

P('O que já foi ajustado', h2)
topico('<b>Celular.</b> O painel virou uma gaveta inferior de meia altura: o mapa fica em '
       'cima e a legenda embaixo, visíveis ao mesmo tempo. Antes era um ou outro — a folha '
       'ocupava a tela inteira quando aberta e, para não cobrir o mapa, abria fechada, de '
       'modo que o celular mostrava um mapa colorido sem explicação nenhuma. Um toque no '
       'cabeçalho expande a gaveta; o botão de fechar recolhe até a barra de título.')
topico('<b>Primeira tela.</b> A abertura dizia "Escala 0-4" e "Maturidade da região", que é '
       'o vocabulário de quem fez o mapa. Agora ela diz o que o mapa descobriu, com os três '
       f'números que sustentam a afirmação: {N_RA_3MAIS} de {N_RA_TOTAL} regiões têm pelo menos '
       f'três dos quatro serviços da cadeia, {milhar(N_MUN_COMPLETOS)} dos {milhar(N_MUN_TOTAL)} '
       f'municípios têm os quatro, e {milhar(N_MUN_ZERO)} não têm nenhum. O vazio está dentro '
       'das regiões, não entre elas.')
topico('<b>A conclusão saiu do rodapé.</b> O achado que mais interessa à política pública — '
       'o que determina a presença de infraestrutura é o tamanho do município, não a renda — '
       'estava no fim do painel da quinta aba. Agora abre com o mapa, resumido, com link para '
       'o cruzamento completo.')
topico('<b>Enquadramento.</b> O painel é uma camada sobre o mapa, e o mapa não sabia disso: o '
       'estado era centralizado na janela inteira, de modo que a faixa oeste — Presidente '
       'Prudente e parte de Araçatuba — ficava atrás do painel. Agora o enquadramento usa o '
       'espaço que sobra de verdade, e o estado aparece inteiro e maior.')
topico('<b>Procedência.</b> O mapa não dizia de quando era o dado nem levava aos documentos. '
       f'Um rodapé em todas as abas agora traz a data-base ({DATA_BASE_TXT}) e o link para os '
       'três PDFs, que já eram publicados no mesmo endereço.')
topico('<b>Ressalvas.</b> A nota sobre a precisão da geocodificação era a única caixa colorida '
       'da tela de abertura, e falava de método antes de a pessoa saber o que era o mapa. Ela '
       f'passou para um bloco recolhido cujo título já mostra os dois números que importam — '
       f'"{PCT_NO_MAPA}% no mapa, {PCT_ENDERECO}% no endereço exato" —, e o bloco se abre '
       'sozinho, dizendo quantos são, quando a região ou o município que está na tela tem '
       'estabelecimentos fora do mapa. A conta também passou a fechar na própria frase: dos '
       f'{milhar(N_FORA_TOTAL)} que ficam de fora, {milhar(N_FORA_RES)} são da base de resíduos '
       f'e {milhar(N_FORA_AMPL)} da ampliação.')
topico('<b>Rotação travada.</b> Dois dedos na tela giravam e inclinavam o mapa, e a rosa dos '
       'ventos não acompanhava: depois do gesto ela apontava para o lado errado, sem como '
       'desfazer.')
topico('<b>A aba Contexto passou a responder ao toque.</b> Ela só reagia ao ponteiro do mouse '
       'parado sobre o município. Num equipamento de toque a aba inteira ficava inerte: tocar '
       'uma cidade não fazia nada, e nada na tela dizia por quê. Agora o toque abre a mesma '
       'ficha com população, densidade, IDHM, indústria e serviços circulares.')
topico('<b>Alvos dimensionados para o dedo</b> onde o equipamento é de toque — caixas de '
       'seleção, botões e o fecho do painel —, sem mudar nada em quem usa mouse. A regra olha '
       'o tipo de ponteiro, não o tamanho da tela: um totem de toque pode ter 1920 px de '
       'largura e ainda assim precisar de alvos maiores.')

P('Modo totem', h2)
P('Como a apresentação será num totem, o mapa ganhou um modo próprio, ligado pelo endereço:')
P('<font face="Courier">https://helanmatos.github.io/mapa-economia-circular-sp/?totem=3</font>', caixa)
P('Nesse modo, o mapa <b>volta sozinho à tela inicial</b> depois de alguns minutos parado. Sem '
  'isso, o totem amanhece preso no município que o último visitante abriu, e quem chega encontra '
  'um recorte sem contexto em vez da abertura. O número depois do sinal de igual são os minutos '
  'de espera (<font face="Courier">?totem=3</font> são três minutos); sem número, são três. '
  'Qualquer toque, clique, tecla ou rolagem reinicia a contagem, então o modo não interrompe '
  'ninguém no meio da leitura.')
P('O modo fica atrás do endereço de propósito. Ligado para todos, ele apagaria a tela de quem '
  'está lendo o mapa no próprio celular — no totem isso é a função, no telefone de uma pessoa '
  'seria um defeito. O endereço sem <font face="Courier">?totem</font> continua sendo o normal, '
  'e é o que deve ser divulgado ao público.')

P('O que melhoraria o mapa e ainda não foi feito', h2)
P('Os itens abaixo foram verificados um a um: <b>o dado existe e a implementação é possível '
  'com as fontes que já estão no projeto</b>. Não entraram nesta rodada, que tratou do celular '
  'e da tela de abertura. Estão em ordem de ganho por esforço.')
tabela([
    [Paragraph('Melhoria', cel_b), Paragraph('Por que importa no evento', cel_b),
     Paragraph('Esforço', cel_b)],
    [Paragraph('<b>Busca por município</b>', cel),
     Paragraph('É a primeira coisa que qualquer pessoa da plateia tenta: "e a minha cidade?". '
               'Hoje só se chega a um município caçando o polígono no mapa', cel),
     Paragraph('Médio', cel)],
    [Paragraph('<b>Ficha fixa da região e do município no painel</b>', cel),
     Paragraph('A tabela de infraestrutura pedida na reunião de setembro (Coleta / Reciclagem / '
               'Tratamento / Orgânicos) existe, mas só como etiqueta que segue o cursor e some '
               'quando ele sai. Quem apresenta com controle remoto não consegue segurá-la, e ao '
               'entrar no município ela deixa de aparecer', cel),
     Paragraph('Baixo', cel)],
    [Paragraph('<b>Nome das 16 regiões sobre o mapa</b>', cel),
     Paragraph('A tela de abertura mostra dezesseis manchas coloridas sem nome. A plateia não '
               'sabe de qual região se está falando sem que alguém diga', cel),
     Paragraph('Baixo', cel)],
    [Paragraph('<b>Explicar os dois totais</b>', cel),
     Paragraph('O Hub conta os quatro serviços do índice e a aba Tratamento conta todas as '
               'camadas, incluindo logística reversa e remanufatura. São recortes diferentes de '
               'propósito, mas nada na tela diz isso — e a diferença aparece em números grandes', cel),
     Paragraph('Baixo', cel)],
    [Paragraph('<b>Ranking comparável das 16 regiões</b>', cel),
     Paragraph('O escopo pede benchmarking regional e identificação de polos. Hoje dá para olhar '
               'uma região de cada vez, não para compará-las numa tabela', cel),
     Paragraph('Médio', cel)],
    [Paragraph('<b>Agregar os pontos por município na aba Tratamento</b>', cel),
     Paragraph('Vinte e quatro mil pontos sobrepostos em sete cores viram confete quando '
               'projetados. É o problema de arquitetura da visualização levantado na análise de '
               'setembro, resolvido no Hub e ainda aberto nessa aba', cel),
     Paragraph('Alto', cel)],
    [Paragraph('<b>Roteiro guiado de paradas</b>', cel),
     Paragraph('O substituto possível do storymap: em vez de foto e história por empresa, de seis '
               'a nove paradas que contam a história do território, cada uma mudando o estado do '
               'mapa e trazendo um parágrafo. Serve de roteiro para quem apresenta e entrega a '
               'mesma narrativa a quem abre o link depois, sozinho', cel),
     Paragraph('Alto', cel)],
    [Paragraph('<b>Endereço que reabre a vista exata, com QR na tela</b>', cel),
     Paragraph('Permite preparar as telas antes da apresentação, colar uma vista específica num '
               'slide e deixar a plateia abrir no celular exatamente o que está no telão', cel),
     Paragraph('Médio', cel)],
    [Paragraph('<b>Baixar o recorte em CSV</b>', cel),
     Paragraph('O gestor sai do evento com a lista da região dele. Recomendado <b>sem telefone e '
               'sem e-mail</b>: os dois campos estão na base, mas um botão de download os '
               'transformaria em lista de prospecção, o que não é o propósito do mapa', cel),
     Paragraph('Médio', cel)],
    [Paragraph('<b>Escala de cor legível para daltônicos</b>', cel),
     Paragraph('A escala de maturidade vai do vermelho ao verde, que é o par que mais colapsa na '
               'forma mais comum de daltonismo. Há um segundo canal (a hachura), mas ele indica '
               'cobertura, não maturidade', cel),
     Paragraph('Alto', cel)],
    [Paragraph('<b>Ficha regional de uma página, 16 PDFs</b>', cel),
     Paragraph('Material para levar do evento: cada gestor sai com a folha da sua região, gerada '
               'pela mesma esteira que produz estes documentos', cel),
     Paragraph('Alto', cel)],
    [Paragraph('<b>Para onde vai o resíduo</b>', cel),
     Paragraph('Traçar o caminho dos municípios até o aterro que os recebe. É a visualização que '
               'mais fala com política pública, e o dado de destino já está na base da CETESB', cel),
     Paragraph('Alto', cel)],
], [5.0 * cm, 9.6 * cm, 1.8 * cm])

P('O que ainda vale decidir', h2)
topico('<b>Testar com três pessoas antes do evento.</b> Vinte minutos, com uma única tarefa: '
       '"descubra como está a sua cidade". O que elas fizerem nos primeiros trinta segundos '
       'decide, sem custo, boa parte das dúvidas de interface que restam. Nenhum dos ajustes '
       'acima foi testado com gente de fora do projeto.')
topico('<b>Se o totem for de toque, não haverá teclado</b> — e é bom saber disso antes de '
       'escolher as próximas melhorias. A busca por município, por exemplo, é a primeira coisa '
       'que uma pessoa tenta, mas depende de digitar: num totem sem teclado físico ela só serve '
       'se o equipamento mostrar o teclado virtual. Vale confirmar com quem monta o estande.')
topico('<b>Levar o mapa também num notebook</b>, além do totem. Se o totem falhar no dia, ou se '
       'a conversa pedir uma região específica, o mapa no notebook responde mais rápido do que '
       'um totem de toque — e o endereço é o mesmo, sem o <font face="Courier">?totem</font>.')

espaco(14)
P('Documentos complementares', h2)
P('Dois documentos aprofundam pontos deste relatório, e ambos estão publicados junto com o mapa:')
topico('<b>Análise estratégica</b> — concentração regional, as regiões com menor densidade de '
       'iniciativas, as lacunas na cadeia circular e os indicadores do item 11 do escopo.')
topico('<b>Documento técnico completo</b> — fontes, método de extração e tratamento, qualidade dos '
       'dados e o detalhamento de cada decisão tomada na construção.')
espaco(6)
# fecha com o endereço do mapa, não do repositório: é o produto que o leitor vai usar
P(f'<b>O mapa está no ar e pode ser acessado agora:</b><br/>'
  f'<link href="{URL_MAPA}" color="#1B5E20"><u>{URL_MAPA}</u></link><br/>'
  f'Os dois documentos acima estão publicados no mesmo endereço.', caixa)


# ---------------------------------------------------------------- capa e rodapé
def capa(canvas, doc):
    w, h = A4
    canvas.saveState()
    canvas.setFillColor(VERDE)
    canvas.rect(0, h - 11.5 * cm, w, 11.5 * cm, stroke=0, fill=1)
    canvas.setFillColor(colors.HexColor('#8BC34A'))
    canvas.rect(0, h - 11.5 * cm, w, 0.28 * cm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont('Corpo', 11)
    canvas.drawString(2 * cm, h - 3 * cm, 'Revolução Circular  ·  Geração 2027  ·  SENAC SP')
    canvas.setFont('Corpo-Negrito', 30)
    canvas.drawString(2 * cm, h - 5.4 * cm, 'Mapa da Economia Circular')
    canvas.setFont('Corpo', 20)
    canvas.drawString(2 * cm, h - 6.5 * cm, 'do Estado de São Paulo')
    canvas.setFont('Corpo', 12.5)
    canvas.drawString(2 * cm, h - 8.6 * cm, 'Relatório de entrega')
    canvas.setFont('Corpo', 10.5)
    canvas.drawString(2 * cm, h - 9.4 * cm, DATA)
    # captura do mapa ocupando a metade inferior da capa, recortada no quadro
    img = PILImage.open(os.path.join(CAPTURAS, '01_hub_estado.jpg'))
    img.thumbnail((1800, 1800))
    capa_img = os.path.join(_tmp, 'capa.jpg')
    img.save(capa_img, 'JPEG', quality=84, optimize=True)
    iw, ih = img.size
    larg = w - 4 * cm
    alt = larg * ih / iw
    # centraliza verticalmente entre a faixa verde e a linha do endereço no rodapé
    topo_livre = h - 11.5 * cm - 1.0 * cm
    fundo_livre = 2.6 * cm
    base = (topo_livre + fundo_livre) / 2 - alt / 2
    canvas.setStrokeColor(LINHA)
    canvas.setLineWidth(0.6)
    canvas.drawImage(capa_img, 2 * cm, base, width=larg, height=alt)
    canvas.rect(2 * cm, base, larg, alt, stroke=1, fill=0)
    canvas.setFillColor(CINZA)
    canvas.setFont('Corpo', 9)
    canvas.drawString(2 * cm, 1.9 * cm, 'Acesse: ' + URL_MAPA)
    canvas.restoreState()


def rodape(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINHA)
    canvas.setLineWidth(0.5)
    canvas.line(2 * cm, 1.45 * cm, A4[0] - 2 * cm, 1.45 * cm)
    canvas.setFont('Corpo', 8)
    canvas.setFillColor(CINZA)
    canvas.drawString(2 * cm, 1.05 * cm, 'Mapa da Economia Circular do Estado de São Paulo  ·  SENAC SP')
    canvas.drawRightString(A4[0] - 2 * cm, 1.05 * cm, f'{doc.page}')
    canvas.restoreState()


# a capa ocupa a primeira página inteira; o conteúdo começa na segunda
story.insert(0, PageBreak())
story.insert(0, Spacer(1, 1))

# checagem de encoding ANTES de gerar: fonte base-14 só tem cp1252, e fora disso o
# caractere vira outro glifo em silêncio (seta vira "fi", emoji vira "n")
_ruins = set()
for fl in story:
    if isinstance(fl, Paragraph):
        for ch in fl.text:
            try:
                ch.encode('cp1252')
            except UnicodeEncodeError:
                _ruins.add(ch)
if _ruins:
    raise SystemExit(f'caracteres fora de cp1252 no texto: {sorted(_ruins)}')

doc = SimpleDocTemplate(SAIDA, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                        topMargin=1.9 * cm, bottomMargin=2 * cm,
                        title='Mapa da Economia Circular do Estado de São Paulo — Relatório de entrega',
                        author='Helan Matos', subject='SENAC SP · Revolução Circular')
doc.build(story, onFirstPage=capa, onLaterPages=rodape)
print(f'-> {SAIDA} ({os.path.getsize(SAIDA) / 1024 / 1024:.2f} MB)')
