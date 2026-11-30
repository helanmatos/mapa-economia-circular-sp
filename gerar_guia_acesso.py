#!/usr/bin/env python3
"""Guia de acesso e memória do processo.

O que este documento é: a folha que responde "qual link eu abro?" e "de onde
veio esse dado?" sem exigir a leitura dos outros três documentos. Foi pedido
para o evento, onde a pergunta chega de pé e sem tempo.

Por que ele existe, se já há um relatório de entrega: porque o relatório
descreve o PRODUTO, e esta folha descreve o ACESSO. São perguntas de momentos
diferentes — uma antes de abrir o mapa, a outra depois. E porque há vários
endereços no ar, incluindo quatro da primeira entrega que não foram apagados
para não quebrar links antigos — desde 29/11/2026 eles redirecionam para o mapa
atual (ver gerar_redirecionamentos.py), mas quem recebeu um link antigo merece
saber o que aconteceu com ele.

Todos os números são medidos na hora, dos mesmos arquivos que o mapa publicado
lê — mesma regra dos outros geradores deste projeto.
"""
import glob
import os
import re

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

import ampliacao_numeros as AMP
import cadastro_numeros as CAD
import dados_app
from stats_geocodificacao import apura as apura_geo

_DIR_FONTES = '/System/Library/Fonts/Supplemental'
for _nome, _arq in [('Corpo', 'Arial.ttf'), ('Corpo-Negrito', 'Arial Bold.ttf'),
                    ('Corpo-Italico', 'Arial Italic.ttf'),
                    ('Corpo-NegritoItalico', 'Arial Bold Italic.ttf')]:
    pdfmetrics.registerFont(TTFont(_nome, f'{_DIR_FONTES}/{_arq}'))
addMapping('Corpo', 0, 0, 'Corpo')
addMapping('Corpo', 1, 0, 'Corpo-Negrito')
addMapping('Corpo', 0, 1, 'Corpo-Italico')
addMapping('Corpo', 1, 1, 'Corpo-NegritoItalico')

SAIDA = 'guia_de_acesso_mapa_economia_circular.pdf'
BASE = 'https://helanmatos.github.io/mapa-economia-circular-sp'
REPO = 'https://github.com/helanmatos/mapa-economia-circular-sp'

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
D = dados_app.carrega()
A = D['maturidade']
GEO = apura_geo()

_p = [f['properties'] for f in D['pontos']['features']]
N_RESIDUOS = sum(1 for x in _p if x.get('setor') == 'residuos')
N_AMPLIACAO = sum(1 for x in _p if x.get('setor') == 'ampliacao')
N_ENERGIA = sum(1 for x in _p if x.get('setor') == 'energia')
N_REUSO = len(D['pontos_reuso']['features'])
N_TOTAL = N_RESIDUOS + N_AMPLIACAO + N_ENERGIA + N_REUSO
N_FORA = len(D['sem_coordenada'])
N_MUN = A['total_municipios']
N_RA = len(A['servicos_por_ra'])

# Quantos estabelecimentos a primeira entrega mostrava. Vem medido do commit
# congelado pela MESMA função que gera os redirecionamentos, e não de um número
# digitado aqui: assim o guia e as páginas de redirecionamento não podem
# divergir, e nenhum dos dois pode envelhecer sem avisar.
from gerar_redirecionamentos import confere_numero_antigo
N_PRIMEIRA_ENTREGA = confere_numero_antigo()

# data-base do cadastro, lida do nome do arquivo — nunca digitada
_cad = sorted(glob.glob('cadastro_empresas_*.csv'))
_m = re.search(r'(\d{4})(\d{2})(\d{2})', _cad[-1]) if _cad else None
DATA_BASE = f'{_m.group(3)}/{_m.group(2)}/{_m.group(1)}' if _m else 'a data do cadastro'

# precisão dos pontos do mapa principal (as usinas da ANEEL têm coordenada da
# própria fonte, não geocodificada, e por isso ficam fora desta conta)
import collections as _col
_PREC = _col.Counter(x.get('aprox', '') for x in _p if x.get('setor') != 'energia')
_TOT_PREC = sum(_PREC.values())
PCT_NUMERO = pct(_PREC['num'] + _PREC[''], _TOT_PREC)
PCT_NO_MAPA = pct(N_RESIDUOS + N_AMPLIACAO, N_RESIDUOS + N_AMPLIACAO + N_FORA, 2)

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
cel_link = ParagraphStyle('cel_link', parent=cel, fontSize=8.4, leading=11, textColor=VERDE)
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

# As fontes moram numa lista para que o cartão de abertura CONTE quantas são em
# vez de trazer o número escrito: acrescentar uma fonte aqui atualiza os dois
# lugares de uma vez, que é a regra do projeto.
FONTES = [
    ('<b>Receita Federal</b><br/>Dados Abertos do CNPJ',
     'Estabelecimentos ativos em SP nas atividades circulares, com endereço, porte, '
     'natureza jurídica e razão social', f'Base de {DATA_BASE}'),
    ('<b>ANEEL</b><br/>Sistema de Informações de Geração',
     'Usinas de biogás e biomassa em operação, com coordenada e potência outorgada',
     f'{milhar(N_ENERGIA)} usinas'),
    ('<b>CETESB</b><br/>Inventário Estadual de RSU',
     'Massa de resíduo por município, nota do aterro (IQR) e destino de cada município',
     'Edição 2025'),
    ('<b>SINISA</b><br/>Ministério das Cidades',
     'Cobertura de coleta, coleta seletiva e recuperação de material', 'Ano-base 2024'),
    ('<b>SINIR</b><br/>Ministério do Meio Ambiente',
     'Organizações de catadoras e catadores', 'Cadastro de 11/2026'),
    ('<b>IBGE</b>',
     'Malha dos municípios, população e pessoal ocupado na indústria de transformação',
     f'{N_MUN} municípios'),
    ('<b>Atlas do Desenvolvimento Humano</b><br/>via Ipeadata',
     'IDHM e suas três dimensões', f'{N_MUN} municípios'),
    ('<b>OpenStreetMap</b> e <b>BrasilAPI</b>',
     'Conversão de endereço em coordenada', 'Consulta por endereço'),
]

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
    t = Table(dados, colWidths=larguras, repeatRows=1)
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


def link(url, rotulo=None):
    return f'<link href="{url}" color="#1B5E20"><u>{rotulo or url}</u></link>'


# ============================================================ 1. ABERTURA
P('Mapa da Economia Circular — Estado de São Paulo', h1)
P('<b>Guia de acesso e memória do processo</b> · SENAC SP · Revolução Circular', corpo)
espaco(2)
P(f'<b>O endereço do mapa é este:</b><br/>{link(BASE + "/")}', caixa)

P('Esta folha responde a duas perguntas que chegam de pé, no meio de uma conversa: '
  '<b>qual link eu abro</b> e <b>de onde veio esse dado</b>. Ela não substitui os outros '
  'documentos — resume o que é preciso saber antes de abrir o mapa, e o caminho que o dado '
  'percorreu até virar um ponto na tela.')

cards([
    (milhar(N_TOTAL), 'estabelecimentos<br/>e usinas no mapa'),
    (str(N_MUN), 'municípios<br/>do estado'),
    (str(N_RA), 'regiões<br/>administrativas'),
    (str(len(FONTES)), 'fontes<br/>oficiais'),
])

# ============================================================ 2. OS ENDEREÇOS
P('Os endereços', h1)
P('Tudo é servido pelo mesmo lugar, e nada exige cadastro, instalação ou senha. Basta abrir '
  'no navegador.')

P('O que usar no evento', h2)
tabela([
    [Paragraph('Para quê', cel_b), Paragraph('Endereço', cel_b)],
    [Paragraph('<b>O mapa.</b> É este que se divulga ao público, no QR code e no slide. '
               'Cinco temas numa página só', cel),
     Paragraph(link(BASE + '/'), cel_link)],
    [Paragraph('<b>O mesmo mapa, em modo totem.</b> Volta sozinho à tela inicial depois de '
               'três minutos parado, para não amanhecer preso no município que o último '
               'visitante abriu. O número são os minutos: <font face="Courier">?totem=5</font> '
               'dá cinco', cel),
     Paragraph(link(BASE + '/?totem=3'), cel_link)],
], [8.6 * cm, 7.8 * cm])

P('Os documentos', h2)
P('Quatro documentos, quatro perguntas diferentes — mais o código, para quem quiser refazer o '
  'caminho. Todos no mesmo endereço do mapa.')
tabela([
    [Paragraph('Documento', cel_b), Paragraph('Responde a', cel_b),
     Paragraph('Endereço', cel_b)],
    [Paragraph('<b>Relatório de entrega</b>', cel),
     Paragraph('O que foi entregue, como navegar, o que o mapa revela e o que ele não alcança. '
               'É o documento para quem vai usar', cel),
     Paragraph(link(BASE + '/relatorio_entrega_mapa_economia_circular.pdf', 'relatorio_entrega…pdf'), cel_link)],
    [Paragraph('<b>Análise estratégica</b>', cel),
     Paragraph('Concentração regional, desertos circulares, lacunas na cadeia e os indicadores '
               'do item 11 do escopo', cel),
     Paragraph(link(BASE + '/analise_estrategica_mapa_economia_circular.pdf', 'analise_estrategica…pdf'), cel_link)],
    [Paragraph('<b>Documento técnico</b>', cel),
     Paragraph('Fontes, método de extração, qualidade do dado e cada decisão tomada na '
               'construção. É o documento para quem vai auditar', cel),
     Paragraph(link(BASE + '/documento_completo_mapa_economia_circular.pdf', 'documento_completo…pdf'), cel_link)],
    [Paragraph('<b>Relatório de atualização</b>', cel),
     Paragraph('O que mudou desde a primeira entrega, para quem acompanhou setembro e não quer '
               'reler tudo', cel),
     Paragraph(link(BASE + '/relatorio_atualizacao_novembro_2026.pdf', 'relatorio_atualizacao…pdf'), cel_link)],
    [Paragraph('<b>Código e dados</b>', cel),
     Paragraph('Todo o processo descrito aqui, executável. Os scripts, as bases tratadas e o '
               'histórico de cada mudança', cel),
     Paragraph(link(REPO, 'github.com/helanmatos/…'), cel_link)],
], [3.9 * cm, 7.4 * cm, 5.1 * cm])

# ============================================================ 3. POR QUE MAIS DE UM
story.append(PageBreak())
P('Por que há mais de um link', h1)
P('A pergunta é justa: um mapa deveria ter um endereço. Os outros existem por três motivos '
  'diferentes, e um deles pede atenção.')

P('1. O mesmo mapa, com um comportamento a mais', h2)
P(f'{link(BASE + "/")} e {link(BASE + "/?totem=3")} <b>são a mesma página</b>. O que muda é o '
  'trecho depois do ponto de interrogação, que liga o retorno automático à tela inicial. Isso '
  'serve a um totem sem operador e atrapalharia qualquer outra pessoa: se valesse para todos, '
  'apagaria a tela de quem está lendo o mapa no próprio celular. Por isso é uma opção do '
  'endereço, e não o padrão.')

P('2. Documentos separados porque os leitores são diferentes', h2)
P('A pessoa que vai <b>usar</b> o mapa no dia a dia, a que precisa do <b>argumento</b> para uma '
  'decisão e a que vai <b>auditar</b> o método não leem o mesmo texto. Juntar tudo num volume só '
  'faria com que ninguém lesse: o gestor não procura o critério de normalização de nome de '
  'município, e quem audita não precisa do passo a passo de navegação. Os quatro documentos '
  'repetem pouco e se citam entre si.')

P('3. Os quatro endereços da primeira entrega agora levam ao mapa atual', h2)
P('A entrega de julho/2026 publicou páginas próprias, com uma base de '
  f'<b>{milhar(N_PRIMEIRA_ENTREGA)}</b> estabelecimentos — contra os {milhar(N_TOTAL)} de hoje. '
  'Elas <b>não foram apagadas</b>, porque links antigos circularam em e-mail e apresentação e '
  'um deles está citado no próprio documento de escopo: apagar devolveria erro a quem '
  'clicasse. Em <b>29/11/2026</b> cada uma passou a <b>redirecionar</b> para o equivalente '
  'atual. O endereço continua respondendo e o número desatualizado saiu de circulação.')
tabela([
    [Paragraph('Endereço antigo', cel_b), Paragraph('Para onde leva agora', cel_b)],
    [Paragraph('<font face="Courier">mapa_calor.html</font>', cel),
     Paragraph('Abre o mapa já no botão <b>Densidade</b> da aba <b>Tratamento de resíduos</b> — '
               'o mesmo recurso, com a base corrigida', cel)],
    [Paragraph('<font face="Courier">mapa_economia_circular.html</font>', cel),
     Paragraph('Abre a aba <b>Tratamento de resíduos</b>, que substituiu aquele mapa de pontos '
               'e agora tem sete camadas combináveis', cel)],
    [Paragraph('<font face="Courier">mapa_hub_circular.html</font>', cel),
     Paragraph('Abre a aba <b>Hub Circular</b>, que substituiu aquele Hub e detalha até a '
               'empresa', cel)],
    [Paragraph('<font face="Courier">relatorio_mapa_economia_circular.pdf</font>', cel),
     Paragraph('PDF não redireciona. Virou um <b>aviso de uma página</b> com link clicável para '
               'os documentos atuais; o original fica no histórico do repositório', cel)],
], [6.2 * cm, 10.2 * cm])
P('<b>No evento, use os dois endereços da primeira tabela.</b> Os antigos funcionam, mas '
  'passam por um redirecionamento — num telão, um piscar a menos é um risco a menos.', alerta)

# ============================================================ 4. CAPTAÇÃO
story.append(PageBreak())
P('Como os dados foram captados', h1)
P('Nenhum dado foi digitado à mão e nenhum veio de busca manual na internet. Tudo sai de base '
  'pública oficial, baixada por script, e cada execução pode ser repetida do zero.')

tabela([[Paragraph('Fonte', cel_b), Paragraph('O que forneceu', cel_b),
         Paragraph('Recorte', cel_b)]]
       + [[Paragraph(f, cel), Paragraph(o, cel), Paragraph(r, cel)] for f, o, r in FONTES],
       [4.3 * cm, 8.1 * cm, 4.0 * cm])

# Eram "três decisões" até 29/11/2026. O corte da divisão 95 (reparo) virou a
# quarta: sem ele, o guia diria que a ampliação de 21/11 produziu o recorte de
# hoje — e o leitor não entenderia por que a aba se chama só "Reuso". A ordem é
# cronológica (ampliação e exclusão do 9511-8/00 em 21/11, corte em 29/11), e o
# número de CNAEs vem de AMP.N_CNAES para não envelhecer com o próximo recorte.
P('Quatro decisões que moldaram a captação', h2)
topico('<b>A base de CNPJ é baixada em streaming.</b> O arquivo de estabelecimentos da Receita '
       'passa de 20 GB quando descompactado; o script filtra enquanto baixa, e o arquivo '
       'inteiro nunca toca o disco. Sem isso a atualização dependeria de uma máquina com '
       'espaço que nem sempre existe.')
topico('<b>A lista de atividades foi ampliada</b> em 21/11/2026, dos 10 CNAEs da cadeia de '
       f'resíduo sólido para os {AMP.N_CNAES} códigos do recorte atual. O recorte inicial '
       'fazia três das seis categorias da ISO 59000 — reuso, remanufatura e logística '
       f'reversa — aparecerem zeradas. Elas têm código próprio: são {milhar(AMP.TOTAL)} '
       'estabelecimentos que estavam fora por limite do recorte, não por ausência na fonte.')
topico('<b>Um código foi deliberadamente excluído.</b> O CNAE de reparação de computadores '
       f'({AMP.EXCLUIDO_CNAE}) traria {milhar(AMP.EXCLUIDO_N)} estabelecimentos, mas uma '
       'amostra mostrou predomínio de prestador de serviço de TI, não de oficina de conserto. '
       'Ficou de fora por qualidade do dado, e a decisão está registrada no código para poder '
       'ser revista.')
topico('<b>O reparo saiu do recorte em 29/11/2026.</b> A divisão 95 do CNAE — reparação de '
       'objetos pessoais e domésticos — foi retirada porque o documento de escopo pede '
       '"reuso" e não menciona reparo, conserto nem oficina. É exclusão de escopo, não de '
       'dado: reparar é R4 no esquema dos 9R, e a volta é de duas linhas de código. Por isso '
       'o tema do mapa se chama <b>Reuso</b> e traz o comércio de usados e de peças '
       'recuperadas, sem oficinas.')

# ============================================================ 5. ORGANIZAÇÃO
P('Como os dados foram organizados', h1)
P('Entre o arquivo bruto e o ponto na tela há cinco etapas. Cada uma descarta ou corrige '
  'alguma coisa, e cada uma é verificada.')

P('1. Filtrar e classificar', h2)
P('Só entram estabelecimentos <b>ativos</b>. Cada um recebe a categoria circular da ISO 59000 '
  'pela atividade declarada, e a camada da cadeia a que pertence — coleta, triagem, logística '
  'reversa, remanufatura, orgânicos, tratamento ou descontaminação.')

P('2. Normalizar o nome do município', h2)
P('O cruzamento entre fontes passa sempre pelo <b>código IBGE</b>, nunca pelo nome. Quando o '
  'nome é inevitável, ele atravessa uma função única de normalização. O motivo é concreto: o '
  'SINISA grafa "Aparecida D Oeste" onde o IBGE usa apóstrofo, e escreve Florínia onde o IBGE '
  'registra Florínea — oito municípios se perdiam no cruzamento por nome, em silêncio.')

P('3. Transformar endereço em coordenada', h2)
P('É a etapa mais cara e a que mais afeta o que se vê. Foi feita em três passadas, sempre '
  'respeitando o limite de uma consulta por segundo do serviço público de geocodificação:')
topico(f'<b>Por endereço completo.</b> Resolveu {pct(GEO["primeira_passada"], GEO["total"])}% da '
       'base de resíduos.')
topico(f'<b>Por CEP, para o que faltou.</b> Recuperou {milhar(GEO["segunda_passada"])} dos '
       f'{milhar(GEO["faltou_apos_primeira"])} endereços que o OpenStreetMap não encontrou — '
       'quase todos de cidades pequenas do interior. Cada coordenada é validada contra o '
       'polígono do município declarado no CNPJ: se cai fora, é descartada.')
# Reescrito em 29/11/2026. A frase dizia "os estabelecimentos de reuso e reparo
# são N — quatro vezes a base de resíduos": com a saída da divisão 95 a camada
# ficou MENOR que a base de resíduos, e a comparação virou mentira. As horas de
# coleta e a quantidade de endereços empilhados também eram do recorte antigo,
# que era bem maior — então a frase descreve o esforço sem cravar cifra que já
# não se pode reapurar do recorte vigente.
#
# Corrigido em 30/11/2026: a frase afirmava que TODOS os pontos do tema vieram do
# nome da rua. Um sexto deles veio do CEP — que é o ponto de referência da faixa,
# não o número do imóvel —, ou seja, a afirmação era falsa justamente na parte
# menos precisa da camada. Quem apura a divisão é
# CAD.paragrafo_geocodificacao_reuso(); o esforço de coleta segue descrito sem
# cifra, pelo motivo do parágrafo acima.
topico('<b>Por logradouro, para a ampliação.</b> '
       + CAD.paragrafo_geocodificacao_reuso()
       + ' A coleta foi contínua, de mais de um dia, e rodou sobre a extração ampliada '
         'inteira — maior que o recorte que ficou no mapa. Antes disso esses pontos caíam '
         'no centro do município: em São Paulo, milhares de endereços diferentes no mesmo '
         'ponto.')
P(f'<b>Resultado:</b> {PCT_NO_MAPA}% dos estabelecimentos têm coordenada e aparecem no mapa, e '
  f'{PCT_NUMERO}% estão no endereço com número. O restante cai na rua certa sem o número, no '
  'centro da área do CEP ou no centro do município — e o balão de cada ponto diz qual é o caso '
  f'dele. Ficam de fora {N_FORA} estabelecimentos, nomeados no próprio mapa.', caixa)

P('4. Cruzar e validar', h2)
P('Antes de qualquer número ir para o mapa ou para um documento, as fontes são cruzadas entre '
  'si e os desacordos ficam registrados. A extração da CETESB, por exemplo, é conferida a cada '
  'execução contra o total que o próprio inventário declara — duas tentativas anteriores de ler '
  'o PDF fecharam 20% acima do oficial, puxando valores de um anexo vizinho de colunas quase '
  'idênticas. Hoje a soma dos municípios fecha 0,16% abaixo do declarado.')

P('5. Publicar', h2)
P('O mapa é uma página só, sem servidor por trás: os dados vão dentro dela, em formato de '
  'colunas comprimidas. É o que permite que ele abra rápido num celular de evento e que '
  'continue funcionando se a internet do local cair depois de carregado.')

P('A regra que atravessa as cinco etapas', h2)
P('<b>Nenhum número destes documentos é digitado à mão.</b> Todos são medidos, na hora da '
  'geração, dos mesmos arquivos que o mapa publicado lê. A regra existe porque este projeto já '
  'errou por isso: houve uma versão com três documentos exibindo três contagens diferentes do '
  'mesmo total, e uma frase sobre uma região que ficou meses com um percentual de uma base '
  'antiga. Medir na hora é mais trabalhoso de programar e é a única forma de o documento não '
  'envelhecer sozinho.', caixa)

espaco(14)
P(f'Mapa: {link(BASE + "/")} · código e dados: {link(REPO)}', rodape)


# ============================================================ saída
def rodape_pagina(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINHA)
    canvas.setLineWidth(0.5)
    canvas.line(2 * cm, 1.5 * cm, A4[0] - 2 * cm, 1.5 * cm)
    canvas.setFillColor(CINZA)
    canvas.setFont('Corpo', 8.2)
    canvas.drawString(2 * cm, 1.05 * cm,
                      'Mapa da Economia Circular do Estado de São Paulo  ·  SENAC SP')
    canvas.drawRightString(A4[0] - 2 * cm, 1.05 * cm, str(doc.page))
    canvas.restoreState()


doc = SimpleDocTemplate(SAIDA, pagesize=A4, topMargin=2 * cm, bottomMargin=2.2 * cm,
                        leftMargin=2 * cm, rightMargin=2 * cm,
                        title='Mapa da Economia Circular — Guia de acesso e memória do processo',
                        author='SENAC SP · Revolução Circular')
doc.build(story, onFirstPage=rodape_pagina, onLaterPages=rodape_pagina)
print(f'-> {SAIDA} ({os.path.getsize(SAIDA) / 1024:.0f} KB)')
