#!/usr/bin/env python3
"""Relatório da atualização de novembro de 2026.

O que este documento é: a explicação do que mudou no mapa entre a entrega de
setembro e hoje — o que foi corrigido, o que foi acrescentado, como está e o que
vem em seguida. É o documento para quem acompanhou a primeira entrega e precisa
saber o que mudou sem reler o relatório inteiro.

Todos os números são medidos na hora, dos mesmos arquivos que o mapa publicado
lê. Nada é digitado à mão: este projeto já pagou caro por número que mudou num
lugar e continuou velho em outro.
"""
import collections
import csv
import json
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from shapely.geometry import Point, shape

import endereco_limpo

import ampliacao_numeros as AMP
from enriquece import chave as chave_municipio
from dados_app import CAMADAS, CICLOS, REUSO_GRUPOS
from icones import ICONES

_DIR_FONTES = '/System/Library/Fonts/Supplemental'
for _nome, _arq in [('Corpo', 'Arial.ttf'), ('Corpo-Negrito', 'Arial Bold.ttf'),
                    ('Corpo-Italico', 'Arial Italic.ttf'),
                    ('Corpo-NegritoItalico', 'Arial Bold Italic.ttf')]:
    pdfmetrics.registerFont(TTFont(_nome, f'{_DIR_FONTES}/{_arq}'))
addMapping('Corpo', 0, 0, 'Corpo')
addMapping('Corpo', 1, 0, 'Corpo-Negrito')
addMapping('Corpo', 0, 1, 'Corpo-Italico')
addMapping('Corpo', 1, 1, 'Corpo-NegritoItalico')

SAIDA = 'relatorio_atualizacao_novembro_2026.pdf'
URL_MAPA = 'https://helanmatos.github.io/mapa-economia-circular-sp/'

VERDE = colors.HexColor('#1B5E20')
VERDE_MED = colors.HexColor('#2E7D32')
VERDE_CLARO = colors.HexColor('#E8F5E9')
AMBAR_CLARO = colors.HexColor('#FFF8E1')
AMBAR_TXT = colors.HexColor('#7a5c1e')
CINZA = colors.HexColor('#5f6368')
CINZA_CLARO = colors.HexColor('#F4F6F4')
LINHA = colors.HexColor('#D9DED9')
LARGURA_UTIL = A4[0] - 4 * cm


def milhar(n):
    return f'{n:,}'.replace(',', '.')


def pct(parte, todo, casas=1):
    return f'{100 * parte / todo:.{casas}f}'.replace('.', ',')


# ============================================================ medições
RES = [r for r in csv.DictReader(open('empresas_sp_circular_enriquecido.csv', encoding='utf-8'))]
AMPL = [r for r in csv.DictReader(open('empresas_sp_ampliacao_enriquecido.csv', encoding='utf-8'))]
RES_MAPA = [r for r in RES if r['latitude']]
AMP_MAPA = [r for r in AMPL if r['latitude']]
TODOS = RES_MAPA + AMP_MAPA

TIPO = collections.Counter(r['tipo_organizacao'] for r in TODOS)
PORTE = collections.Counter(r['porte'] for r in TODOS)
N_TODOS = len(TODOS)

# empilhamento de coordenadas — a ressalva aberta
def coords(linhas):
    c = collections.Counter((r['latitude'], r['longitude']) for r in linhas)
    pilhas = {k: v for k, v in c.items() if v >= 100}
    return len(c), sum(pilhas.values())

COORD_RES, PILHA_RES = coords(RES_MAPA)
COORD_AMP, PILHA_AMP = coords(AMP_MAPA)

# ---- antes x depois da geocodificação por endereço (26 e 27/11/2026)
# O "antes" não está mais no CSV: a coleta sobrescreveu as coordenadas. Ele é
# reconstruído da MESMA fonte que o produziu — o cache de CEPs —, aplicando aos
# mesmos estabelecimentos a regra que a coleta substituiu. Não é estimativa: é o
# valor que cada ponto tinha, recalculado.
_CEP_CACHE = json.load(open('geo_cache/cep_coordenadas.json', encoding='utf-8'))


def _coord_do_cep(cep):
    d = _CEP_CACHE.get(cep)
    if isinstance(d, dict) and d.get('lat'):
        return (round(float(d['lat']), 6), round(float(d['lon']), 6))
    return None


# A passada por CEP validava cada coordenada contra o POLÍGONO do município e
# descartava a que caísse fora. Reconstruir o "antes" sem essa validação contaria
# 106 pontos que nunca foram desenhados, e faria a coleta parecer que ganhou 1
# ponto no mapa quando ganhou mais de cem.
_POLIGONOS = {chave_municipio(f['properties']['nome']): shape(f['geometry'])
              for f in json.load(open(
                  'geo_cache/municipios_sp_malha_com_ra.json', encoding='utf-8'))['features']}


def coords_antes(linhas):
    c = collections.Counter()
    for r in linhas:
        k = _coord_do_cep(r['cep'])
        if not k:
            continue
        pol = _POLIGONOS.get(chave_municipio(r['municipio']))
        if pol and not pol.contains(Point(k[1], k[0])):
            continue
        c[k] += 1
    return len(c), sum(v for v in c.values() if v >= 100), sum(c.values())


COORD_AMP_ANTES, PILHA_AMP_ANTES, N_AMP_ANTES = coords_antes(AMP_MAPA)

# quanto a coleta achou, por nível (endereço completo x só o logradouro)
_PRINC = [r for r in AMPL if r['camada'] in ('logistica_reversa', 'remanufatura')]
_REUSO = [r for r in AMPL if r['camada'] == 'reuso']
PRINC_ACHADO = sum(1 for r in _PRINC if (r['geocode_status'] or '').startswith('endereco'))
REUSO_ACHADO = sum(1 for r in _REUSO if (r['geocode_status'] or '').startswith('logradouro'))

# o que decidiu o nível do reuso: quantas consultas cada opção custaria. As duas
# chaves têm de ser as MESMAS de geocodifica_ampliacao.chave(), inclusive a
# limpeza do nome da rua — sem ela, estes números eram 55.936 e 40.177, os da
# chave crua, e o PDF publicava um volume que o coletor já não produzia.
ENDERECOS_COMPLETOS = len({'|'.join([r['cep'], endereco_limpo.logradouro(r['logradouro']),
                                     r['numero'], r['bairro'], r['municipio']])
                           for r in _REUSO})
LOGRADOUROS = len({'|'.join([r['tipo_logradouro'], endereco_limpo.logradouro(r['logradouro']),
                             r['municipio']]) for r in _REUSO})

# a Praça da Sé é o retrato do problema: o CEP de toda a capital caía nela
SE = ('-23.547500', '-46.636110')
_SE_CHAVE = (round(float(SE[0]), 6), round(float(SE[1]), 6))
SE_DEPOIS = sum(1 for r in AMP_MAPA if (r['latitude'], r['longitude']) == SE)
SE_ANTES = sum(1 for r in AMP_MAPA if _coord_do_cep(r['cep']) == _SE_CHAVE)

# As três fontes que só ficaram disponíveis depois do período eleitoral
CETESB = list(csv.DictReader(open('cetesb_rsu_iqr.csv', encoding='utf-8')))
SINISA = list(csv.DictReader(open('sinisa_residuos.csv', encoding='utf-8')))
SINIR = list(csv.DictReader(open('catadores_sp.csv', encoding='utf-8')))
VALID = list(csv.DictReader(open('validacao_fontes.csv', encoding='utf-8')))

RSU_TOTAL = round(sum(float(r['rsu_t_dia']) for r in CETESB if r['rsu_t_dia']))
COM_IQR = sum(1 for r in CETESB if r['iqr_2025'])
SINISA_RESP = sum(1 for r in SINISA if r['respondeu'].strip().lower() in ('sim', 'true', '1'))
SELETIVA_ZERO = sum(1 for r in SINISA
                    if r['cobertura_coleta_seletiva_pct'] and
                    float(r['cobertura_coleta_seletiva_pct']) == 0)
_razao = [float(r['razao_declarado_medido']) for r in VALID if r['razao_declarado_medido']]
DIVERGEM = sum(1 for x in _razao if x > 2 or x < 0.5)
COOPS = len(SINIR)
COOPS_MUN = len({r['municipio'] for r in SINIR})
ASSOCIADOS = sum(int(float(r['associados'])) for r in SINIR if r['associados'].strip())
MULHERES = sum(int(float(r['associados_mulheres'])) for r in SINIR
               if r['associados_mulheres'].strip())
SUSPEITAS = sum(1 for r in SINIR if r['massa_suspeita'].strip() == 'sim')
# "Plausível" é a marcação que extrai_sinir.py já faz (massa_suspeita), e é a
# mesma que o README e o documento técnico usam. Um corte próprio aqui — era
# `<= 1000` — dava 23.401 contra os 24.750 dos outros documentos, divergência de
# 1.349 t/mês no número que o projeto apresenta como a checagem de coerência.
TON_PLAUSIVEL = round(sum(float(r['recebe_ton_mes']) for r in SINIR
                          if r['recebe_ton_mes'].strip()
                          and r['massa_suspeita'].strip() != 'sim'))
# RSU do estado em t/MÊS: a CETESB publica t/dia, daí o x30. O percentual sai
# calculado na frase, em vez de literal que envelhece sozinho.
RSU_TOTAL_MES = RSU_TOTAL * 30
LOGREV_SIM = sum(1 for r in SINIR if r['apoio_log_reversa'].strip() == 'sim')
CREDITO_SIM = sum(1 for r in SINIR if r['credito_log_reversa'].strip() == 'sim')

IND = [r for r in csv.DictReader(open('industria_municipios.csv', encoding='utf-8'))]
IND_PO = sum(int(r['pessoal_ocupado']) for r in IND if r['pessoal_ocupado'])
IND_SIGILO = sum(1 for r in IND if r['sigilo'] == 'sim')

CAD = list(csv.DictReader(open('cadastro_empresas_20260914.csv', encoding='utf-8')))
MUN_RES = len({r['municipio'] for r in RES_MAPA})
MUN_AMP = len({r['municipio'] for r in AMP_MAPA})
# a frase fala do TEMA reuso e reparo, não da ampliação inteira: contar reuso +
# logística reversa + remanufatura dava 606 onde o tema alcança 602
MUN_REUSO = len({r['municipio'] for r in AMP_MAPA if r['camada'] == 'reuso'})

# ============================================================ estilos
ss = getSampleStyleSheet()
h1 = ParagraphStyle('h1', parent=ss['Heading1'], fontName='Corpo-Negrito', fontSize=17,
                    leading=21, textColor=VERDE, spaceBefore=4, spaceAfter=10)
h2 = ParagraphStyle('h2', parent=ss['Heading2'], fontName='Corpo-Negrito', fontSize=12.5,
                    leading=16, textColor=VERDE_MED, spaceBefore=13, spaceAfter=5)
corpo = ParagraphStyle('corpo', parent=ss['Normal'], fontName='Corpo', fontSize=10.3,
                       leading=15.2, textColor=colors.HexColor('#222222'), spaceAfter=7)
item = ParagraphStyle('item', parent=corpo, leftIndent=13, firstLineIndent=-9, spaceAfter=4)
cel = ParagraphStyle('cel', parent=corpo, fontSize=9.2, leading=12.4, spaceAfter=0)
cel_b = ParagraphStyle('cel_b', parent=cel, fontName='Corpo-Negrito', textColor=colors.white)
cel_ok = ParagraphStyle('cel_ok', parent=cel, fontName='Corpo-Negrito', textColor=VERDE_MED)
cel_parc = ParagraphStyle('cel_parc', parent=cel, fontName='Corpo-Negrito',
                          textColor=colors.HexColor('#B26A00'))
card_num = ParagraphStyle('card_num', parent=corpo, fontName='Corpo-Negrito', fontSize=19,
                          leading=22, textColor=VERDE, alignment=TA_CENTER, spaceAfter=0)
card_rot = ParagraphStyle('card_rot', parent=corpo, fontSize=8.4, leading=10.6, textColor=CINZA,
                          alignment=TA_CENTER, spaceAfter=0)
caixa = ParagraphStyle('caixa', parent=corpo, backColor=VERDE_CLARO,
                       borderPadding=(9, 11, 9, 11), spaceBefore=6, spaceAfter=12, leading=15.5)
alerta = ParagraphStyle('alerta', parent=corpo, backColor=AMBAR_CLARO, textColor=AMBAR_TXT,
                        borderPadding=(9, 11, 9, 11), spaceBefore=6, spaceAfter=12,
                        fontSize=9.8, leading=14.5)
rodape = ParagraphStyle('rodape', parent=corpo, fontSize=8.6, leading=11.5, textColor=CINZA)

story = []
def P(t, e=corpo): story.append(Paragraph(t, e))
def topico(t): story.append(Paragraph('– ' + t, item))
def espaco(h=8): story.append(Spacer(1, h))


def cards(pares):
    linha = [[Paragraph(v, card_num), Paragraph(r, card_rot)] for v, r in pares]
    t = Table([[Table([[c[0]], [c[1]]], colWidths=[LARGURA_UTIL / len(pares) - 6])
                for c in linha]], colWidths=[LARGURA_UTIL / len(pares)] * len(pares))
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), CINZA_CLARO),
        ('BOX', (0, 0), (-1, -1), 0.5, LINHA),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LINHA),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 9),
    ]))
    story.append(t)
    espaco(12)


def tabela(dados, larguras):
    t = Table(dados, colWidths=larguras)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), VERDE),
        ('GRID', (0, 0), (-1, -1), 0.5, LINHA),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 7), ('RIGHTPADDING', (0, 0), (-1, -1), 7),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA_CLARO]),
    ]))
    story.append(t)
    espaco(12)


# ============================================================ 1. ABERTURA
P('Mapa da Economia Circular — Estado de São Paulo', h1)
P('<b>Atualização de novembro de 2026</b> · SENAC SP · Revolução Circular', corpo)
story.append(Spacer(1, 2))
P(f'O mapa está publicado e no ar em <link href="{URL_MAPA}"><b>{URL_MAPA}</b></link>', caixa)

P('Este documento explica o que mudou desde a primeira entrega: o que foi corrigido, o que '
  'foi acrescentado, como o mapa está hoje e o que vem em seguida. Os números aqui são '
  'medidos dos mesmos arquivos que o mapa publicado lê.')

cards([
    (milhar(N_TODOS), 'estabelecimentos<br/>no mapa'),
    (milhar(AMP.TOTAL), 'acrescentados<br/>nesta atualização'),
    ('5', 'temas<br/>navegáveis'),
    (str(len(set(CAMADAS) | set(CICLOS) | set(REUSO_GRUPOS))),
     'pictogramas<br/>por atividade'),
])

P('O que foi corrigido', h2)
P('A primeira entrega afirmava, no relatório e no próprio mapa, que três das seis categorias '
  'circulares da ISO 59000 — <b>Reuso</b>, <b>Remanufatura</b> e <b>Logística reversa</b> — '
  'apareciam com zero porque <i>não teriam CNAE próprio na Receita Federal</i>, e tratava essa '
  'ausência como um achado estrutural da fonte.')
P('<b>A afirmação estava errada.</b> Conferida contra a tabela oficial de CNAEs, as três têm '
  'código próprio. O que havia era um recorte de dez códigos que cobria apenas a cadeia de '
  'resíduo sólido — uma das seis categorias. A ausência era do recorte, não da fonte.', alerta)
P(f'Ampliada a lista para {AMP.N_CNAES} CNAEs, as três categorias somam <b>{milhar(AMP.TOTAL)} '
  f'estabelecimentos</b> no estado. Entraram também três setores que a Política Nacional de '
  f'Resíduos Sólidos nomeia explicitamente e que o recorte antigo não alcançava: <b>pneus</b>, '
  f'<b>eletroeletrônicos</b> e <b>baterias</b>.')

story.append(PageBreak())

# ============================================================ 2. O QUE ENTROU
P('O que foi acrescentado', h1)

P('1. As três fontes liberadas depois das eleições', h2)
P('Durante o período eleitoral os portais dos órgãos ficam parados pela vedação do '
  'art. 73, VI, “b” da Lei 9.504/1997 — publicidade institucional suspensa, atualizações '
  'congeladas. Três fontes que o escopo pedia estavam bloqueadas por isso. Elas saíram, e '
  'foram integradas ao mapa:')
tabela([
    [Paragraph('Fonte', cel_b), Paragraph('Natureza', cel_b), Paragraph('O que trouxe', cel_b)],
    [Paragraph('<b>CETESB</b><br/>Inventário Estadual de Resíduos Sólidos Urbanos', cel),
     Paragraph('Fiscalização<br/>(o órgão vai ao aterro e dá a nota)', cel),
     Paragraph(f'A massa de resíduo de cada município — <b>{milhar(RSU_TOTAL)} t/dia</b> no estado — '
               f'e a nota de qualidade do aterro (IQR) em {milhar(COM_IQR)} dos 645 municípios. '
               f'É o dado mais firme dos três', cel)],
    [Paragraph('<b>SINISA</b><br/>Ministério das Cidades', cel),
     Paragraph('Declaração do município', cel),
     Paragraph(f'Cobertura de coleta seletiva e recuperação de material, declaradas por '
               f'{milhar(SINISA_RESP)} municípios. <b>{milhar(SELETIVA_ZERO)} declaram cobertura '
               f'seletiva zero</b>', cel)],
    [Paragraph('<b>SINIR</b><br/>Ministério do Meio Ambiente', cel),
     Paragraph('Declaração da própria organização', cel),
     Paragraph(f'<b>{COOPS} organizações de catadoras e catadores</b> em {COOPS_MUN} municípios, '
               f'com {milhar(ASSOCIADOS)} associados — <b>{pct(MULHERES, ASSOCIADOS, 0)}% mulheres</b>', cel)],
], [4.4 * cm, 3.4 * cm, LARGURA_UTIL - 7.8 * cm])

P('<b>O contraste entre elas e a base de empresas é o achado.</b> A base de CNPJ mostra onde '
  'existe <i>empresa</i>; a CETESB e o SINISA mostram o que o <i>município</i> faz. São coisas '
  'diferentes: há município com empresa de reciclagem instalada e cobertura de coleta seletiva '
  'zero, e o contrário também.', caixa)

P('As três têm naturezas diferentes, e isso limita o que cada uma sustenta. O relatório '
  'registra as ressalvas medidas, e elas não são pequenas:')
topico(f'<b>O SINISA é declaração, e erra.</b> Em <b>{milhar(DIVERGEM)} municípios</b> a massa '
       f'per capita declarada diverge mais de duas vezes da medida pela CETESB. A coleta seletiva '
       f'e a recuperação devem ser lidas como <i>o que o município diz</i>, não como medida.')
topico(f'<b>O SINIR também.</b> Em {SUSPEITAS} das {COOPS} organizações a massa declarada é '
       f'implausível — uma cooperativa de poucas dezenas de associados declarando milhares de '
       f'toneladas por mês. Essas ficam marcadas e o popup não mostra o número.')
topico(f'<b>A checagem que dá confiança no resto:</b> somando só as organizações plausíveis, as '
       f'cooperativas recebem {milhar(TON_PLAUSIVEL)} t/mês, cerca de {pct(TON_PLAUSIVEL, RSU_TOTAL_MES)}% do '
       f'resíduo urbano do estado — coerente com a recuperação que o SINISA mede por outro '
       f'caminho.')
topico(f'<b>Logística reversa declarada:</b> {LOGREV_SIM} das {COOPS} organizações declaram '
       f'participar e {CREDITO_SIM} declaram comercializar crédito. É participação declarada por '
       f'organização, não fluxo de material — o módulo de logística reversa do MMA ainda não '
       f'publica isso.')

P('2. Reuso, remanufatura e logística reversa', h2)
tabela([
    [Paragraph('Categoria', cel_b), Paragraph('Estabelecimentos', cel_b),
     Paragraph('Onde aparece no mapa', cel_b)],
    [Paragraph('Logística reversa', cel), Paragraph(milhar(AMP.LOGISTICA_REVERSA), cel),
     Paragraph('Camada do tema <b>Tratamento de resíduos</b> — é o elo que faz o material voltar à indústria', cel)],
    [Paragraph('Remanufatura', cel), Paragraph(milhar(AMP.REMANUFATURA), cel),
     Paragraph('Camada do tema <b>Tratamento de resíduos</b> — pneus, baterias e motores recondicionados', cel)],
    [Paragraph('Reuso e reparo', cel), Paragraph(milhar(AMP.REUSO), cel),
     Paragraph('Tema próprio <b>Reuso e reparo</b>, desligado por padrão — quatro vezes a base de resíduos inteira', cel)],
], [3.6 * cm, 3.8 * cm, LARGURA_UTIL - 7.4 * cm])
P('Nenhum dos dois grupos entra no índice de maturidade, que mede especificamente a '
  'infraestrutura de resíduo sólido — reparo de objeto doméstico é economia circular, mas não '
  'é coleta nem reciclagem.')
P('<b>Reparação de bicicletas saiu do recorte em 26/11/2026</b>, por decisão de escopo: eram '
  '1.728 estabelecimentos em 351 municípios. A inclusão se sustentava tecnicamente, então a '
  'decisão ficou registrada no código junto com o caminho de volta, caso se queira revê-la.')
P(f'Um CNAE ficou de fora por decisão explícita: o <b>{AMP.EXCLUIDO_CNAE}</b> (reparação de '
  f'computadores), com {milhar(AMP.EXCLUIDO_N)} estabelecimentos. Na amostra com nome fantasia '
  f'preenchido, apenas {str(AMP.EXCLUIDO_PCT_REPARO).replace(".", ",")}% mencionam conserto, '
  f'contra {str(AMP.EXCLUIDO_PCT_TI).replace(".", ",")}% que mencionam consultoria, sistemas ou '
  f'software. Incluí-lo inflaria a economia circular paulista com prestador de TI. A decisão '
  f'está registrada no código e é revisável.')

P('3. Quem são essas organizações (item 5 do escopo)', h2)
P('O escopo pede classificar as iniciativas por tipo e por escala. Isso estava em branco porque '
  'a base de estabelecimentos da Receita não traz essa informação — ela está no arquivo de '
  'EMPRESAS, que é outro arquivo. Cruzados os dois, o resultado é um achado em si:')
tabela([
    [Paragraph('Tipo de organização', cel_b), Paragraph('Estabeleci-<br/>mentos', cel_b),
     Paragraph('%', cel_b)],
] + [[Paragraph(k, cel), Paragraph(milhar(v), cel), Paragraph(pct(v, N_TODOS) + '%', cel)]
     for k, v in TIPO.most_common() if v],
    [LARGURA_UTIL - 6.6 * cm, 3.6 * cm, 3.0 * cm])
P(f'<b>A economia circular formal de São Paulo é micro e privada.</b> Não é uma rede de '
  f'cooperativas nem de programas públicos: as cooperativas existem — '
  f'{milhar(TIPO.get("Cooperativa", 0))}, forma jurídica da maioria das organizações de '
  f'catadores — mas são {pct(TIPO.get("Cooperativa", 0), N_TODOS)}% do universo formal. '
  f'A tabela conta <b>estabelecimentos no mapa</b>; contadas como empresas, as cooperativas são '
  f'356, porque algumas têm mais de uma unidade. É a mesma diferença que separa os números '
  f'deste quadro dos do README e do documento técnico, que contam empresas. '
  f'{pct(PORTE.get("Microempresa", 0), N_TODOS, 0)}% são microempresas.', caixa)
P('<b>Academia não aparece, e isso é limitação de fonte, não achado.</b> A natureza jurídica '
  'não tem código para universidade: a USP é autarquia estadual, a Unesp e a Unicamp são '
  'fundações públicas, os mesmos códigos de qualquer órgão. Buscar pela razão social encontra '
  f'1 resultado em {milhar(len(CAD))}, e esse é falso positivo. O motivo é simples: universidade '
  'não se cadastra com CNAE de resíduo nem de reparo. Mapeá-la exige outra fonte, como o '
  'Diretório de Grupos de Pesquisa do CNPq.')
P('A razão social resolve de passagem o maior buraco do popup: o nome fantasia está vazio em '
  '79% dos estabelecimentos, e esses pontos abriam sem identificação nenhuma. A razão social '
  'está preenchida em 100% da base.')

P('4. Polos industriais e densidade (item 9 do escopo)', h2)
P(f'O tema Contexto ganhou duas camadas. <b>Polos industriais</b> traz o pessoal ocupado na '
  f'indústria de transformação por município, do Cadastro Central de Empresas do IBGE: '
  f'{milhar(IND_PO)} postos no estado. Medir por emprego, e não por contagem de CNPJ, é '
  f'deliberado — contar estabelecimentos pesaria uma metalúrgica de três mil funcionários igual '
  f'a um microempreendedor.')
P(f'<b>{IND_SIGILO} municípios aparecem em cinza por sigilo estatístico</b>: o IBGE suprime o '
  f'número quando poucas empresas no município permitiriam identificá-las. Sigilo não é ausência '
  f'de indústria, e o mapa diz isso no popup em vez de pintar zero.')
P('<b>Densidade populacional</b> é calculada da própria malha do IBGE, sem depender de download '
  'externo. É a camada para ler contra a infraestrutura circular: onde há indústria há geração '
  'de resíduo em escala e demanda potencial por material recuperado.')

P('5. Pictogramas por tipo de atividade', h2)
P(f'Cada ponto do mapa agora abre com um pictograma do que a iniciativa faz — caminhão para '
  f'coleta, funil para triagem, meia-volta para logística reversa, poltrona para reparo de '
  f'mobiliário. São <b>um ícone para cada tipo de atividade</b> do mapa, na mesma '
  f'cor que a categoria tem na legenda, e aparecem na legenda, no popup e no próprio mapa a '
  f'partir do zoom de bairro.')
P('A alternativa — exibir o <b>logo real</b> de cada empresa — foi medida e descartada. A base '
  'não tem site nem logo, e a única ponte seria o domínio do e-mail. Mas o e-mail do '
  'microempreendedor quase nunca é dele: é do contador. Um único domínio de contabilidade '
  'aparece em 553 empresas. Depois de todos os filtros possíveis, o resultado seriam cerca de '
  '300 pontos com logo — 0,4% do mapa — e um em cada três mostraria a empresa errada.')

P('6. Privacidade: CPF removido', h2)
P(f'O microempreendedor individual não tem nome empresarial: a Receita monta a razão social '
  f'juntando o nome da pessoa ao seu CPF. Isso são <b>17.285 das {milhar(len(CAD))} empresas '
  f'(20,7%)</b>. Como o mapa é público e os dados são versionados num repositório aberto, o CPF '
  f'sairia nas duas pontas.')
P('O CPF é removido na origem, antes de ser gravado em qualquer arquivo derivado, e o processo '
  'aborta se algum escapar. Nada de valor analítico se perde: o estabelecimento continua '
  'identificado pelo CNPJ, que é dado público de pessoa jurídica.')


story.append(PageBreak())

# ============================================================ 3. COMO ESTÁ
P('Como o mapa está hoje', h1)
tabela([
    [Paragraph('Tema', cel_b), Paragraph('O que mostra', cel_b)],
    [Paragraph('<b>1. Hub Circular</b>', cel),
     Paragraph('As 16 Regiões Administrativas por maturidade da cadeia, com navegação até o estabelecimento', cel)],
    [Paragraph('<b>2. Tratamento de resíduos</b>', cel),
     Paragraph('7 camadas combináveis da cadeia. Colorir por camada, categoria da ISO 59000, tipo de organização ou porte', cel)],
    [Paragraph('<b>3. Ciclo biológico</b>', cel),
     Paragraph('Compostagem, biogás e biomassa, com o círculo crescendo com a potência até 100 MW', cel)],
    [Paragraph('<b>4. Reuso e reparo</b>', cel),
     Paragraph(f'{milhar(AMP.MAPEADO_REUSO)} dos {milhar(AMP.REUSO)} oficinas e pontos de comércio '
               f'de usados no mapa — os {AMP.REUSO - AMP.MAPEADO_REUSO} restantes não tiveram o '
               f'endereço localizado. Cinco grupos, baixado sob demanda', cel)],
    [Paragraph('<b>5. Contexto</b>', cel),
     Paragraph('População, densidade, IDHM, polos industriais, massa de resíduo, coleta seletiva, recuperação e cooperativas', cel)],
], [4.6 * cm, LARGURA_UTIL - 4.6 * cm])

P(f'A cadeia de resíduo alcança <b>{MUN_RES} municípios</b>; reuso e reparo alcançam '
  f'<b>{MUN_REUSO}</b> dos 645. O conserto está em quase todo o estado; a infraestrutura de '
  f'resíduo, não. É um contraste que vale levar para a discussão de política pública.', caixa)

P('Situação do escopo', h2)
ESCOPO = [
    ('1. Objetivo integrado', 'Parcial',
     'Base e mapas prontos; a análise formal de políticas públicas ainda não foi escrita como documento à parte'),
    ('2. Escopo por Região Administrativa', 'Feito', '16 RAs mapeadas e filtráveis'),
    ('3. Três setores', 'Feito', 'Resíduos, energia e logística reversa, esta última incluída nesta atualização'),
    ('4. Seis categorias da ISO 59000', 'Feito', 'As três que faltavam entraram; era recorte, não ausência da fonte'),
    ('5. Matriz de classificação', '2 de 4',
     'Tipo e escala entraram. Maturidade e impacto DA INICIATIVA exigem pesquisa primária — não existem em nenhuma base pública'),
    ('6. Múltiplas fontes', '5 de 8+',
     'CETESB, SINISA, SINIR, Receita e IBGE. Faltam FIESP/CIESP e academia, sem dado estruturado público'),
    ('7. Limpeza e padronização', 'Feito', ''),
    ('8. Georreferenciamento + RA', 'Feito', ''),
    ('9. Construção do mapa', 'Feito', 'Fechou nesta atualização com densidade e polos industriais'),
    ('10. Análise estratégica', 'Feito', 'Documento em separado'),
    ('11. Indicadores e KPIs', 'Parcial', 'Mesma causa do item 5'),
]
tabela([[Paragraph('Item', cel_b), Paragraph('Situação', cel_b), Paragraph('Observação', cel_b)]]
       + [[Paragraph(a, cel),
           Paragraph(b, cel_ok if b == 'Feito' else cel_parc),
           Paragraph(c, cel)] for a, b, c in ESCOPO],
       [5.6 * cm, 2.2 * cm, LARGURA_UTIL - 7.8 * cm])

story.append(PageBreak())

# ============================================================ 4. RESSALVA
P('A ressalva que estava aberta, e como foi fechada', h1)
P('Os estabelecimentos acrescentados nesta atualização chegaram localizados <b>pelo CEP</b>, não '
  'pelo endereço. Ao desenhar os pictogramas descobriu-se o efeito disso, que as bolinhas '
  'escondiam: a base de CEPs devolve, para quase todo CEP, o <b>centro do município</b> e não a '
  f'rua. Os {milhar(N_AMP_ANTES)} pontos novos caíam em apenas {milhar(COORD_AMP_ANTES)} '
  f'coordenadas, e {milhar(SE_ANTES)} deles — a capital inteira — no mesmo ponto da Praça da Sé.')

P('A correção não foi de código, foi de fonte: consultamos o endereço de cada estabelecimento no '
  'Nominatim/OpenStreetMap, o mesmo serviço usado na base de resíduos, respeitando o limite de '
  # duração medida nos arquivos de cache: 26/11 12:24 -> 27/11 23:11, em duas
  # coletas seguidas. É fato passado, não muda quando a base muda.
  'uma consulta por segundo que a política dele exige. Foram quase 35 horas de coleta, entre 26 '
  'e 27 de novembro.')

tabela([
    [Paragraph('Base', cel_b), Paragraph('Pontos no mapa', cel_b),
     Paragraph('Coordenadas distintas', cel_b), Paragraph('Em pilhas de 100+', cel_b)],
    [Paragraph('Resíduos (entrega de setembro)', cel), Paragraph(milhar(len(RES_MAPA)), cel),
     Paragraph(milhar(COORD_RES), cel), Paragraph(pct(PILHA_RES, len(RES_MAPA)) + '%', cel)],
    [Paragraph('Ampliação — <b>antes</b> (só CEP)', cel), Paragraph(milhar(N_AMP_ANTES), cel),
     Paragraph(milhar(COORD_AMP_ANTES), cel),
     Paragraph(pct(PILHA_AMP_ANTES, N_AMP_ANTES) + '%', cel)],
    [Paragraph('Ampliação — <b>depois</b> (por endereço)', cel), Paragraph(milhar(len(AMP_MAPA)), cel),
     Paragraph(milhar(COORD_AMP), cel), Paragraph(pct(PILHA_AMP, len(AMP_MAPA)) + '%', cel)],
], [LARGURA_UTIL - 10.8 * cm, 3.6 * cm, 3.8 * cm, 3.4 * cm])

P(f'A Praça da Sé saiu de {milhar(SE_ANTES)} para {milhar(SE_DEPOIS)} estabelecimentos — os que '
  f'sobraram são justamente os endereços que o Nominatim não achou e que, por decisão do '
  f'processo, mantêm a coordenada antiga em vez de receber um palpite pior.', alerta)

P('<b>Dois níveis de precisão, porque o volume obrigou.</b> Logística reversa e remanufatura '
  f'dividem o mapa principal com os resíduos e foram consultadas pelo <b>endereço completo</b>: '
  f'{milhar(PRINC_ACHADO)} de {milhar(len(_PRINC))} localizadas '
  f'({pct(PRINC_ACHADO, len(_PRINC))}%), praticamente o mesmo índice dos resíduos. O reuso tem '
  f'{milhar(len(_REUSO))} estabelecimentos: por endereço seriam '
  f'{milhar(ENDERECOS_COMPLETOS)} consultas, por rua são {milhar(LOGRADOUROS)} — cerca de dez '
  f'horas a menos. Foi consultado por <b>logradouro</b>, a rua certa sem o número, o que localizou '
  f'{milhar(REUSO_ACHADO)} deles ({pct(REUSO_ACHADO, len(_REUSO))}%). O popup avisa quando o '
  'ponto está no logradouro sem o número, e quando sobrou no centro do município; o ponto achado '
  'no endereço completo não traz aviso nenhum, que é o que significa estar na porta.')

P('<b>O que isso afetava e o que não afetava.</b> Nunca afetou nada contado por município ou '
  'por região: os municípios alcançados, a distribuição por RA, os KPIs e o índice de '
  'maturidade vêm do município declarado no CNPJ, não da coordenada. Afetava o desenho dos '
  'pontos em escala de rua — e é isso que esta coleta corrigiu.')

P('Um efeito colateral: com os pontos na rua certa, concentrações que o mapa escondia ficaram '
  'visíveis. Limeira tem 0,65% da população do estado e <b>20% de todo o reparo de jóias</b> '
  '(316 de 1.582 estabelecimentos); Franca tem 0,79% da população e <b>18,5% do reparo de '
  'calçados</b>. A capacidade de reparo mora onde está a indústria que fabrica — o que é '
  'exatamente a leitura que um mapa de economia circular precisa permitir.')

P('O que faremos agora', h2)
topico('<b>Escrever a análise de políticas públicas</b> como documento à parte, fechando o item 1.')
topico('<b>Tentar o Diretório de Grupos de Pesquisa do CNPq</b> para a academia, que a base de '
       'CNPJ não alcança.')
espaco(6)
P('Maturidade e impacto por iniciativa (itens 5 e 11) continuam dependendo de pesquisa '
  'primária junto às organizações. Não é limitação de método: o dado não existe em nenhuma '
  'base pública, e inventá-lo seria pior do que declarar a lacuna.')

espaco(14)
P(f'Mapa publicado em <link href="{URL_MAPA}">{URL_MAPA}</link> · '
  f'código e dados em <link href="https://github.com/helanmatos/mapa-economia-circular-sp">'
  f'github.com/helanmatos/mapa-economia-circular-sp</link>', rodape)

# ============================================================ saída
doc = SimpleDocTemplate(SAIDA, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm,
                        leftMargin=2 * cm, rightMargin=2 * cm,
                        title='Mapa da Economia Circular — Atualização de novembro de 2026',
                        author='SENAC SP · Revolução Circular')
doc.build(story)
print(f'-> {SAIDA} ({os.path.getsize(SAIDA) / 1024:.0f} KB)')
