#!/usr/bin/env python3
"""Gera o PDF de Análise Estratégica (itens 10 e 11 do Escopo de Construção)."""
import duckdb
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, HRFlowable, PageBreak)

SAIDA = 'analise_estrategica_mapa_economia_circular.pdf'

VERDE = colors.HexColor('#1B5E20')
VERDE_MED = colors.HexColor('#2E7D32')
VERDE_CLARO = colors.HexColor('#E8F5E9')
AMBAR_CLARO = colors.HexColor('#FFF8E1')
CINZA = colors.HexColor('#555555')

con = duckdb.connect()

t_res = "read_csv('empresas_sp_circular_enriquecido.csv', header=true, all_varchar=true)"
t_en = "read_csv('energia_biomassa_biogas_enriquecido.csv', header=true, all_varchar=true)"
# A ampliação de 21/11/2026 (reuso, logística reversa e remanufatura) também é
# categoria circular e precisa entrar na contagem por categoria. Enquanto não
# entrava, a tabela imprimia ZERO para essas três — e o texto em volta usava o
# zero como achado, dizendo que elas "não existem no cadastro". Têm CNAE próprio
# e somam dezenas de milhares de estabelecimentos; ver ampliacao_numeros.py.
t_amp = "read_csv('empresas_sp_ampliacao_enriquecido.csv', header=true, all_varchar=true)"

# O CSV da ampliação é a extração de 21/11/2026 e continua trazendo CNAEs que
# saíram do recorte DEPOIS dela: reparação de bicicletas em 26/11 e a divisão 95
# inteira (reparação de objetos pessoais e domésticos) em 29/11/2026. Quem manda
# no recorte é cnaes_circulares.TODOS, nunca o CSV — sem este filtro a tabela de
# categoria imprimia 58.647 em Reuso enquanto o app publicado mostrava 14.211.
# É o mesmo defeito que ampliacao_numeros.py apanhou em si mesmo em 29/11/2026.
from cnaes_circulares import TODOS as _CNAES_TODOS

_AMP_NO_MAPA = ("latitude != '' AND cnae_principal IN ("
                + ', '.join(f"'{_c}'" for _c in sorted(_CNAES_TODOS)) + ')')

total_residuos = con.sql(f"SELECT count(*) FROM {t_res} WHERE latitude != ''").fetchone()[0]
total_energia = con.sql(f"SELECT count(*) FROM {t_en}").fetchone()[0]
total_geral = total_residuos + total_energia

# A tabela de CATEGORIA CIRCULAR inclui a ampliação desde 27/11/2026; sem um
# denominador próprio, as sete linhas somariam muito mais de 100%.
total_ampliacao = con.sql(f"SELECT count(*) FROM {t_amp} WHERE {_AMP_NO_MAPA}").fetchone()[0]
total_circular = total_geral + total_ampliacao

por_ra = con.sql(f"""
    WITH u AS (
        SELECT regiao_administrativa FROM {t_res} WHERE latitude != '' AND regiao_administrativa != ''
        UNION ALL
        SELECT regiao_administrativa FROM {t_en} WHERE regiao_administrativa != ''
    )
    SELECT regiao_administrativa, count(*) n FROM u GROUP BY 1 ORDER BY 2 DESC
""").fetchall()

n_municipios_ra = con.sql("""
    SELECT regiao_administrativa, count(*) FROM read_csv('municipios_regiao_administrativa.csv', header=true)
    GROUP BY 1
""").fetchall()
n_municipios_ra = dict(n_municipios_ra)

# ATENCAO: ordenar pelo valor ARREDONDADO embaralha a tabela. Aracatuba (6,3721) e
# Presidente Prudente (6,3962) viram 6,4 as duas; o empate caia na ordem original e
# punha Presidente Prudente como 3o deserto, contradizendo a legenda logo abaixo.
# Mesmo caso em Ribeirao Preto (20,96) x Sao Jose dos Campos (21,00). A chave e o
# valor cheio; o arredondado existe so para exibir.
por_ra_norm = sorted(
    [(ra, n, n_municipios_ra.get(ra, 1),
      round(n / n_municipios_ra.get(ra, 1), 1),
      n / n_municipios_ra.get(ra, 1)) for ra, n in por_ra],
    key=lambda x: x[4]
)

# cobertura territorial e índice de maturidade vêm do módulo compartilhado, para a
# análise nunca divergir do mapa publicado
import maturidade as _mat
from enriquece import chave as _chave
from enriquece import chave as _chave_ra
import ampliacao_numeros as AMP

_A = _mat.apura(con)
_malha = {f['properties']['municipio_norm'] for f in _A['geojson_mun']['features']}
_com_ponto = set()
for _t, _f in ((t_res, "latitude != ''"), (t_en, '1=1')):
    for (_m,) in con.sql(f'SELECT DISTINCT municipio FROM {_t} WHERE {_f}').fetchall():
        _com_ponto.add(_chave(_m))
_com_ponto &= _malha
N_MUN = len(_A['geojson_mun']['features'])
COBERTOS = len(_com_ponto)
PCT_COB = f'{100 * COBERTOS / N_MUN:.1f}'.replace('.', ',')
SEM_COB = N_MUN - COBERTOS
PCT_SEM = f'{100 * SEM_COB / N_MUN:.1f}'.replace('.', ',')
DIST = _A['dist_municipal']
import csv as _csv, math as _math, statistics as _st
_ctx = {r['cod_ibge']: r for r in _csv.DictReader(open('contexto_municipios.csv', encoding='utf-8'))}
_pares = [(float(c['idhm']), int(c['populacao']), f['properties']['nivel'])
          for f in _A['geojson_mun']['features']
          for c in [_ctx.get(f['properties']['codarea'])] if c and c['idhm'] and c['populacao']]


def _corr(xs, ys):
    mx, my = _st.mean(xs), _st.mean(ys)
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    return num / (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5


R_POP = f"{_corr([_math.log10(x[1]) for x in _pares], [x[2] for x in _pares]):.2f}".replace('.', ',')
R_IDHM = f"{_corr([x[0] for x in _pares], [x[2] for x in _pares]):.2f}".replace('.', ',')
POP0 = f'{int(_st.median([x[1] for x in _pares if x[2] == 0])):,}'.replace(',', '.')
POP4 = f'{int(_st.median([x[1] for x in _pares if x[2] == 4])):,}'.replace(',', '.')
MEDIA_MAT = f"{_A['media_estadual']:.2f}".replace('.', ',')

por_categoria = con.sql(f"""
    WITH u AS (
        SELECT categoria_circular FROM {t_res} WHERE latitude != ''
        UNION ALL
        SELECT categoria_circular FROM {t_en}
        UNION ALL
        SELECT categoria_circular FROM {t_amp} WHERE {_AMP_NO_MAPA}
    )
    SELECT categoria_circular, count(*) n FROM u GROUP BY 1 ORDER BY 2 DESC
""").fetchall()

def num(v, casas=1):
    """Decimal com virgula, isolado. Nunca encadear .replace na frase inteira:
    isso troca tambem o ponto final e o separador de milhar."""
    return f'{v:.{casas}f}'.replace('.', ',')


PCT_GSP = f'{100 * por_ra[0][1] / total_geral:.0f}'

# RSU por RA, da CETESB. Escrito a mao, este paragrafo trazia "13.345 t/dia, 32,5%";
# o medido e mais que o dobro da fatia. Numero de fonte externa tambem se apura.
import collections as _coll
_ra_mun = {_chave_ra(_r['municipio']): _r['regiao_administrativa']
           for _r in __import__('csv').DictReader(open('municipios_regiao_administrativa.csv', encoding='utf-8'))}
_pop_mun = {}
for _r in __import__('csv').DictReader(open('contexto_municipios.csv', encoding='utf-8')):
    try:
        _pop_mun[_chave_ra(_r['municipio'])] = float(_r['populacao'])
    except (ValueError, KeyError):
        pass
_rsu_ra, _pop_ra, _rsu_total = _coll.Counter(), _coll.Counter(), 0.0
for _r in __import__('csv').DictReader(open('cetesb_rsu_iqr.csv', encoding='utf-8')):
    _k = _chave_ra(_r['municipio'])
    _v = float(_r['rsu_t_dia'] or 0)
    _rsu_total += _v
    if _k in _ra_mun:
        _rsu_ra[_ra_mun[_k]] += _v
        if _k in _pop_mun:
            _pop_ra[_ra_mun[_k]] += _pop_mun[_k]
_GSP = '1ª Grande SP'
RSU_GSP = f'{_rsu_ra[_GSP]:,.0f}'.replace(',', '.')
RSU_TOTAL = f'{_rsu_total:,.0f}'.replace(',', '.')
PCT_RSU_GSP = f'{100 * _rsu_ra[_GSP] / _rsu_total:.1f}'.replace('.', ',')
RSU_PC_GSP = f'{1000 * _rsu_ra[_GSP] / _pop_ra[_GSP]:.2f}'.replace('.', ',')
RAZAO = f'{por_ra_norm[-1][4] / por_ra_norm[0][4]:.0f}'

# Os tres desertos saem da propria ordenacao por densidade, nao de nomes fixos:
# a atualizacao da base de jun->set/2026 trocou a ordem entre os dois primeiros.
def _curto(ra):
    # tira o ordinal da RA ('16a Itapeva' -> 'Itapeva') para citar na prosa
    return ra.split(' ', 1)[1] if ' ' in ra else ra


DESERTOS = [_curto(x[0]) for x in por_ra_norm[:3]]
DESERTOS_TXT = f'{DESERTOS[0]}, {DESERTOS[1]} e {DESERTOS[2]}'

ss = getSampleStyleSheet()
h1 = ParagraphStyle('h1', parent=ss['Heading1'], textColor=VERDE, fontSize=14, spaceBefore=16, spaceAfter=6)
h2 = ParagraphStyle('h2', parent=ss['Heading2'], textColor=VERDE_MED, fontSize=11.5, spaceBefore=10, spaceAfter=4)
titulo = ParagraphStyle('titulo', parent=ss['Title'], textColor=VERDE, fontSize=20, leading=25)
sub = ParagraphStyle('sub', parent=ss['Normal'], textColor=CINZA, fontSize=11, spaceAfter=2)
corpo = ParagraphStyle('corpo', parent=ss['Normal'], fontSize=10.5, leading=15, spaceAfter=6)
item = ParagraphStyle('item', parent=corpo, leftIndent=12, spaceAfter=4)
cel = ParagraphStyle('cel', parent=ss['Normal'], fontSize=9.5, leading=12)
cel_b = ParagraphStyle('cel_b', parent=cel, textColor=colors.white, fontName='Helvetica-Bold')
rodape = ParagraphStyle('rodape', parent=ss['Normal'], fontSize=8, textColor=CINZA, alignment=1)

def _cabe(ch):
    try:
        ch.encode('cp1252')
        return True
    except UnicodeEncodeError:
        return False


story = []
def P(txt, st=corpo): story.append(Paragraph(txt, st))
def SP_(h=8): story.append(Spacer(1, h))

P('Análise Estratégica', titulo)
P('Mapa de Economia Circular — Estado de SP', sub)
P('Itens 10 e 11 do Escopo de Construção · Revolução Circular, Geração 2027 (GD 1) · emitido em 06/07/2026, revisado em 29/11/2026', sub)
SP_(4)
story.append(HRFlowable(width='100%', thickness=2, color=VERDE_MED, spaceAfter=10))

total_geral_fmt = f'{total_geral:,}'.replace(',', '.')
P('Objetivo deste documento', h1)
P('Este documento aplica a análise estratégica prevista no escopo formal do projeto '
  '(identificação de regiões de alta/baixa concentração, setores mais e menos desenvolvidos, '
  'lacunas na cadeia) sobre a base de dados construída até o momento: empresas de resíduos sólidos '
  '(via CNPJ da Receita Federal) e usinas de energia por biogás/biomassa (via ANEEL). '
  f'Ao todo, <b>{total_geral_fmt} iniciativas</b> foram identificadas e georreferenciadas.')

P('Revisões: o que mudou desde a primeira versão', h1)
P('Esta análise foi emitida pela primeira vez em 06/07/2026 sobre 8.958 iniciativas e revisada '
  'duas vezes. Em <b>setembro/2026</b>, porque 17% dos endereços não haviam sido localizados no '
  'mapa — o OpenStreetMap mapeia mal as ruas de cidades pequenas, e a falha se concentrava no '
  'interior (19,3% fora da Grande SP e de Santos, contra 13,0% na Grande SP), embora não '
  'exatamente nas regiões mais carentes: Itapeva, o deserto nº 1, teve a pior taxa do estado '
  '(26,8%), mas Registro, outro dos três, teve a menor (2,8%). Uma segunda rodada de '
  'localização, pelo CEP, fechou essa lacuna.')
P('Em <b>novembro/2026</b>, por um motivo mais sério: a extração da base do CNPJ descartava '
  'linha malformada em silêncio (<i>ignore_errors</i> no leitor de CSV) e perdia <b>32% dos '
  'estabelecimentos</b>. A perda era enviesada por idade do cadastro — cerca de 90% de captura '
  'nos registros recentes (90% dos abertos de 2022 em diante) contra cerca de 29% nos anteriores '
  'a 2018 — mas <b>não</b> por região, por '
  'tamanho de município nem por IDH. A base foi reconstruída com a edição de 14/09/2026 e um '
  f'leitor que registra as rejeições, e passou a ter <b>{total_geral_fmt} iniciativas</b>.')
P('<b>As conclusões mudaram de intensidade, não de natureza.</b> O ranking de carência regional é '
  'o mesmo (apenas os dois primeiros colocados trocaram de posição entre si), as três regiões '
  'identificadas como desertos circulares continuam sendo as mesmas, e o achado de que a presença '
  'de infraestrutura segue a escala e não a renda ficou mais forte. O que mudou foram os valores '
  f'absolutos: a distância entre a região mais concentrada e a mais carente, antes estimada em '
  f'cerca de 40 vezes e depois em 33, é de {RAZAO} vezes.',
  ParagraphStyle('rev', parent=corpo, backColor=AMBAR_CLARO,
  borderPadding=(8, 10, 8, 10), spaceBefore=4, spaceAfter=12))

P('Revisão de novembro/2026: o resíduo entra na conta', h1)
P('Até aqui esta análise media <b>onde existe empresa</b>. As três fontes liberadas depois do '
  'período eleitoral — Inventário da CETESB, SINISA e SINIR — medem <b>quanto resíduo existe e o '
  'que acontece com ele</b>, e isso muda o peso de algumas conclusões.')
P('<b>O estado recupera 0,5% do resíduo que coleta</b> (mediana municipal; a média é 2,8%). '
  'São 41.017 t/dia de resíduo urbano, das quais 11.553 só na capital. Ou seja: o problema '
  'identificado nesta análise como ausência de infraestrutura tem, do outro lado, uma massa '
  'que quase inteira não volta para a cadeia.', ParagraphStyle('rev2', parent=corpo,
  backColor=AMBAR_CLARO, borderPadding=(8, 10, 8, 10), spaceBefore=4, spaceAfter=12))
P('<b>337 municípios (52,2%) mandam o resíduo para fora do próprio território.</b> Esse número '
  'sustenta diretamente a recomendação de arranjo intermunicipal que esta análise já fazia a '
  'partir do achado de escala: a dependência entre municípios não é hipótese, é o arranjo que '
  'já existe — só que sem desenho e sem contrapartida para quem recebe.', item)
P('<b>535 municípios (82,9%) não têm nenhuma organização de catadores cadastrada no SINIR.</b> '
  'São 212 organizações em 110 municípios, com 6.503 associados. A inclusão de catadores que a '
  'Política Nacional de Resíduos Sólidos exige não tem, na maior parte do estado, agente '
  'organizado para acontecer.', item)
P('<b>A dependência de aterro de terceiros concentra risco.</b> Sete municípios dispõem fora de '
  'São Paulo — Andradina e Mirandópolis em Três Lagoas (MS), Aramina e Igarapava em Uberaba (MG), '
  'Arapeí e Bananal em Barra Mansa (RJ) e Ribeira em Rio Negrinho (SC) — e por isso não entram no '
  'enquadramento de qualidade da CETESB, que só avalia aterro paulista. Outros três ficam sem '
  'nota em 2025 por outro motivo, dispondo dentro do estado.', item)

P('Panorama geral', h1)
P(f'A base cobre <b>{COBERTOS} de {N_MUN} municípios ({PCT_COB}%)</b> do estado de São Paulo com '
  f'pelo menos uma iniciativa mapeada. <b>{SEM_COB} municípios ({PCT_SEM}%)</b> não têm nenhuma '
  'iniciativa identificada — o que não significa ausência real de atividade, mas que a fonte usada '
  '(CNPJ + ANEEL) não capturou nada com sede nesses municípios.')
P(f'Olhando a cadeia completa em vez da simples presença: apenas <b>{DIST[4]} municípios</b> têm os '
  f'quatro serviços (coleta, reciclagem, tratamento e orgânicos), <b>{DIST[3]}</b> têm três e '
  f'<b>{DIST[0]}</b> não têm nenhum. A média estadual é de {MEDIA_MAT} serviço por município. '
  'Esse é o dado que separa "a região tem o serviço em algum lugar" de "o município tem o serviço" '
  '— e é nessa diferença que mora o problema, como mostra a seção de insights.')

story.append(PageBreak())
P('Concentração regional e "desertos circulares"', h1)
P('A tabela abaixo usa um indicador normalizado — iniciativas por município dentro de cada '
  'Região Administrativa (RA) — para evitar que regiões simplesmente maiores (mais municípios) '
  'pareçam artificialmente mais desenvolvidas.')

dados_ra = [[Paragraph('Região Administrativa', cel_b), Paragraph('Iniciativas', cel_b),
             Paragraph('Municípios', cel_b), Paragraph('Iniciativas/Município', cel_b)]]
for ra, n, nm, norm, _cheio in por_ra_norm:
    dados_ra.append([Paragraph(ra, cel), Paragraph(f'{n:,}'.replace(',', '.'), cel),
                      Paragraph(str(nm), cel), Paragraph(num(norm), cel)])
tbl_ra = Table(dados_ra, colWidths=[6.5*cm, 3*cm, 3*cm, 4*cm], repeatRows=1)
tbl_ra.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('BACKGROUND', (0, 1), (-1, 3), colors.HexColor('#FFEBEE')),  # 3 mais carentes em destaque
    ('BACKGROUND', (0, -1), (-1, -1), VERDE_CLARO),  # mais concentrada em destaque
    ('ROWBACKGROUNDS', (0, 4), (-1, -2), [colors.white, colors.HexColor('#F5F5F5')]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_ra)
SP_(6)
P(f'<b>Em vermelho</b>: as 3 regiões com menor densidade de iniciativas por município — '
  f'{DESERTOS_TXT}. Itapeva e Registro (Vale do Ribeira) são as duas Regiões Administrativas de '
  'menor IDHM do estado — Itapeva à frente, com 0,695 contra 0,703 de Registro, ambas bem abaixo '
  'dos 0,733 da terceira colocada —, o que confere credibilidade ao achado. '
  f'<b>Em verde</b>: a Grande SP, com {RAZAO} vezes mais iniciativas por município que a '
  f'{por_ra_norm[0][0]}, a menos densa do estado.')

P('Lacunas na cadeia circular', h1)

# Por tamanho. A ordem fixa anterior empurrava Reuso, Remanufatura e Logística
# reversa para o fim, pintadas de vermelho como "as 3 zeradas" — o que deixou de
# ser verdade com a ampliação de 21/11/2026.
por_categoria_dict = dict(por_categoria)
categorias_todas = [c for c, _ in sorted(por_categoria_dict.items(), key=lambda kv: -kv[1]) if c]

# A LEITURA da tabela também é apurada, não escrita. Até 29/11/2026 Reuso tinha
# 58.647 pontos, dominava a tabela com folga, e o parágrafo que a introduzia
# anunciava "um desequilíbrio estrutural importante". O corte da divisão 95
# encolheu a camada, o topo virou empate — e a frase passou a afirmar o
# contrário do que a tabela logo abaixo mostra. Quem lidera, por quanto, quem
# vem em seguida e o que fica na cauda sai daqui, da própria contagem: assim o
# próximo ajuste de recorte reescreve a leitura junto com os números.
_LINEAR = 'Tratamento/disposição'  # gestão linear; não é uma das seis da ISO
_cat_iso = [c for c in categorias_todas if c != _LINEAR]


def _pct_cat(cat):
    return num(100 * por_categoria_dict.get(cat, 0) / total_circular)


def _lista(itens):
    """'a, b e c' — a vírgula antes do "e" não existe em português."""
    return itens[0] if len(itens) == 1 else ', '.join(itens[:-1]) + ' e ' + itens[-1]


_CAT1, _CAT2, _CAT3 = _cat_iso[0], _cat_iso[1], _cat_iso[2]
_PCT_TOPO2 = num(100 * (por_categoria_dict[_CAT1] + por_categoria_dict[_CAT2]) / total_circular)
# O empate é condição medida, não figura de linguagem: se o topo se abrir outra
# vez, a frase troca de forma em vez de mentir.
_EMPATADAS = 100 * (por_categoria_dict[_CAT1] - por_categoria_dict[_CAT2]) / total_circular < 5
_TOPO_TXT = (
    f'<b>{_CAT1} ({_pct_cat(_CAT1)}%) e {_CAT2} ({_pct_cat(_CAT2)}%) estão praticamente '
    f'empatadas</b>, separadas por '
    f'{AMP.milhar(por_categoria_dict[_CAT1] - por_categoria_dict[_CAT2])} iniciativas'
    if _EMPATADAS else
    f'<b>{_CAT1} lidera, com {_pct_cat(_CAT1)}%</b> contra {_pct_cat(_CAT2)}% de {_CAT2}')
# A cauda é descrita pelo que a contagem deixa no fim, nunca por nomes fixos: a
# glosa logo abaixo ("reindustrializam... ciclo biológico") vale para a cauda de
# hoje — Remanufatura, Valorização energética e Bioeconomia — e precisa ser
# reconferida se a ordem das categorias mudar.
_CAUDA = _cat_iso[3:]
_CAUDA_TXT = _lista([f'{c} com {_pct_cat(c)}%' for c in _CAUDA])
_PCT_CAUDA = num(100 * sum(por_categoria_dict[c] for c in _CAUDA) / total_circular)
_SEIS_TXT = ('as seis aparecem com contagem própria' if len(_cat_iso) == 6
             else f'{len(_cat_iso)} das seis aparecem com contagem própria')

P('Classificando as iniciativas nas 6 categorias circulares previstas pela ISO 59000 (item 4 '
  'do escopo) — mais "Tratamento/disposição", que não é uma delas e é mantido à parte por ser '
  f'gestão linear de resíduos, conforme as limitações —, {_SEIS_TXT}. {_TOPO_TXT}, e juntas '
  f'respondem por {_PCT_TOPO2}% de tudo que está mapeado; {_CAT3} vem em seguida, com '
  f'{_pct_cat(_CAT3)}%. Não há, portanto, uma categoria dominante: o que a tabela mostra é uma '
  f'cauda fina — {_CAUDA_TXT} somam {_PCT_CAUDA}% do total. As etapas que reindustrializam o '
  'material ou o devolvem ao ciclo biológico aparecem em escala muito menor do que as que o '
  'recolhem e o revendem, e é aí que está a lacuna de cadeia:')
dados_cat = [[Paragraph('Categoria circular', cel_b), Paragraph('Iniciativas', cel_b), Paragraph('%', cel_b)]]
for cat in categorias_todas:
    n = por_categoria_dict.get(cat, 0)
    pct = num(100*n/total_circular) + '%' if n else '—'
    dados_cat.append([Paragraph(cat, cel), Paragraph(f'{n:,}'.replace(',', '.') if n else '0', cel), Paragraph(pct, cel)])
tbl_cat = Table(dados_cat, colWidths=[7*cm, 4*cm, 3*cm])
tbl_cat.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F5F5')]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_cat)
SP_(6)
# Os dois números da MESMA camada de reuso apareciam a quatro parágrafos de
# distância sem explicação: a tabela acima conta ponto no mapa (só o que tem
# coordenada) e os parágrafos abaixo contam estabelecimento na base. Ambos
# certos, medidas diferentes — dizer isso uma vez evita que o leitor leia
# divergência onde há duas contagens. A diferença entre eles é apurada, não
# escrita; no dia em que a geocodificação fechar, ela vira zero sozinha.
P(f'Duas contagens, ditas de uma vez: a tabela acima conta <b>ponto no mapa</b> — o '
  f'estabelecimento que tem coordenada e por isso aparece desenhado —, '
  f'{AMP.milhar(AMP.MAPEADO_REUSO)} em Reuso; os parágrafos abaixo contam '
  f'<b>estabelecimento na base</b>, com ou sem coordenada, {AMP.milhar(AMP.REUSO)} em Reuso. '
  f'A diferença são os {AMP.milhar(AMP.REUSO - AMP.MAPEADO_REUSO)} endereços que a '
  f'geocodificação não localizou.')
P(AMP.paragrafo_correcao())
P(AMP.paragrafo_resultado())
P(AMP.paragrafo_criterio())
# O corte da divisão 95 em 29/11/2026 encolheu a camada de reuso de 58.647 para
# 14.211 pontos, e um documento de leitura estratégica não pode mostrar a camada
# menor sem dizer o que saiu e o que isso custou. A história vem inteira de
# AMP.paragrafo_corte_reparo() — reescrevê-la aqui era garantir que as versões
# divergissem na terceira revisão, que é exatamente o erro que o módulo evita.
P(AMP.paragrafo_corte_reparo())
P('A lacuna que de fato permanece é outra, e mais estreita: o CNAE identifica a <b>atividade '
  'econômica da empresa</b>, não a <b>iniciativa ou o programa</b>. Um consórcio intermunicipal de '
  'resíduos, um programa de logística reversa de uma fabricante ou um projeto de extensão '
  'universitária não têm CNPJ próprio e continuam invisíveis a esta fonte. Fechar isso exige '
  'levantamento primário — FIESP/CIESP, associações setoriais, cooperativas e, para a academia, o '
  'Diretório de Grupos de Pesquisa do CNPq.')
P(AMP.paragrafo_exclusao())

P('Insights estratégicos', h1)
P('— O <b>interior do estado concentra a quase totalidade da capacidade de Valorização '
  'energética</b> (biogás/biomassa), muito acima de sua participação em Reciclagem — coerente '
  'com o parque sucroalcooleiro da região. Há potencial de expandir a leitura para bioeconomia '
  'mais ampla nessas regiões.', item)
grande_sp_fmt = f'{por_ra[0][1]:,}'.replace(',', '.')
P(f'— A <b>Região Metropolitana (Grande SP) concentra {PCT_GSP}% de toda a base</b> '
  f'({grande_sp_fmt} de {total_geral_fmt} iniciativas), mas é justamente onde a lacuna de FLUXO de logística '
  f'reversa provavelmente mais dói: é a região de maior geração de resíduo urbano '
  f'do estado — {RSU_GSP} das {RSU_TOTAL} t/dia medidas pela CETESB, {PCT_RSU_GSP}% do total — e '
  f'também a de maior geração por habitante ({RSU_PC_GSP} kg/hab.dia). Qual é a fatia de '
  'eletroeletrônicos e de embalagens nesse volume, nenhuma das fontes abertas usadas aqui mede.', item)
# Perfil e posição da camada de reuso, apurados — não escritos. Este marcador
# dizia, até 29/11/2026, "Reuso é hoje a maior categoria do mapa ... oficinas de
# conserto e comércio de usados, micro e privadas, espalhadas por 602 municípios"
# e as quatro afirmações morreram juntas com o corte da divisão 95: não há mais
# oficina na camada, Reciclagem voltou à frente no ranking, e o recorte de
# municípios e o perfil de porte eram da camada antiga. Reapurar aqui é o que
# impede a frase de envelhecer de novo no próximo corte.
_reuso_n, _reuso_mun, _reuso_micro = con.sql(f"""
    SELECT count(*), count(DISTINCT municipio),
           count(*) FILTER (WHERE porte = 'Microempresa')
    FROM {t_amp} WHERE {_AMP_NO_MAPA} AND categoria_circular = 'Reuso'
""").fetchone()
PCT_REUSO_MICRO = num(100 * _reuso_micro / _reuso_n)
_pos_reuso = categorias_todas.index('Reuso') + 1
_POS_REUSO = {1: 'a maior', 2: 'a segunda maior', 3: 'a terceira maior'}.get(
    _pos_reuso, f'a {_pos_reuso}ª maior')
_ATRAS_DE = '' if _pos_reuso == 1 else f', atrás de {categorias_todas[0]}'
P(f'— <b>Reuso é {_POS_REUSO} categoria do mapa</b> ({AMP.milhar(_reuso_n)} pontos com '
  f'coordenada{_ATRAS_DE}), e quase não se parece com infraestrutura de resíduo: é comércio de usados e '
  f'de peças recuperadas — ferro-velho, brechó, desmanche —, {PCT_REUSO_MICRO}% microempresas, '
  f'em {_reuso_mun} municípios. Até 21/11/2026 as três categorias apareciam zeradas aqui, por '
  f'limite do recorte de CNAEs e não da fonte; desde 29/11/2026 a camada é só a ponta de '
  f'revenda, porque a reparação saiu por escopo. A lacuna que resta não é de contagem, é de '
  f'fluxo: quanto material cada uma movimenta nenhuma base pública mede.', item)
P('— <b>O vazio está dentro das regiões, não entre elas.</b> Todas as 16 Regiões Administrativas '
  'têm ao menos três dos quatro serviços da cadeia em algum ponto do território, o que faria o '
  f'estado parecer resolvido. Mas só {DIST[4]} dos {N_MUN} municípios têm a cadeia completa e '
  f'{DIST[0]} não têm nenhum serviço. O problema não é a ausência de infraestrutura na região: '
  'é a distância até ela dentro da própria região.', item)
P('— <b>O que determina a presença de infraestrutura é a escala, não a renda.</b> Cruzando com os '
  'dados do IBGE e do Atlas do Desenvolvimento Humano, a presença de serviços acompanha o tamanho '
  f'da população (correlação de {R_POP} com o logaritmo da população, que é a forma de medir numa '
  f'grandeza tão assimétrica) muito mais de perto do que o IDH ({R_IDHM}). A população '
  f'mediana salta de {POP0} habitantes nos municípios sem nenhum serviço para {POP4} nos que têm '
  f'os quatro, enquanto o IDH médio quase não se move. Isso desloca a recomendação: um município '
  'de 4 mil habitantes não sustenta aterro licenciado nem usina de triagem por mais renda que '
  'tenha, e a resposta passa por <b>consórcios intermunicipais, transbordo e escala '
  'compartilhada</b> em vez de instalação nova em cada município.', item)
# O RAZAO e o gap da PIOR colocada; a 3a tem gap menor. Citar "o gap de N vezes"
# para as tres atribui a todas o numero da primeira.
_gaps = [f'{_curto(_x[0])} {f"{por_ra_norm[-1][4]/_x[4]:.0f}"}×' for _x in por_ra_norm[:3]]
P(f'— <b>{DESERTOS_TXT}</b> são candidatas naturais a receber incentivo/fomento '
  'público direcionado (item "apoio à formulação de políticas públicas" do escopo), dado o gap '
  f'frente à Grande SP: {", ".join(_gaps)}.', item)

story.append(PageBreak())
P('Indicadores e KPIs (item 11 do escopo)', h1)
kpi_dados = [
    [Paragraph('Indicador', cel_b), Paragraph('Valor', cel_b)],
    [Paragraph('Nº de iniciativas mapeadas', cel), Paragraph(f'{total_geral:,}'.replace(',', '.'), cel)],
    [Paragraph('Cobertura territorial (municípios com ao menos 1 iniciativa)', cel),
     Paragraph(f'{PCT_COB}% ({COBERTOS} de {N_MUN})', cel)],
    # Denominador = total_circular, o mesmo da tabela de categoria. Com
    # total_geral (que exclui a ampliação) o MESMO indicador saía 94,3% aqui e
    # 17,8% lá, no mesmo PDF.
    [Paragraph('Nº de estabelecimentos circulares (com a ampliação)', cel),
     Paragraph(f'{total_circular:,}'.replace(',', '.'), cel)],
    [Paragraph('% categoria Reciclagem', cel), Paragraph(num(100*por_categoria_dict.get("Reciclagem",0)/total_circular) + '%', cel)],
    [Paragraph('% categoria Valorização energética', cel), Paragraph(num(100*por_categoria_dict.get("Valorização energética",0)/total_circular) + '%', cel)],
    [Paragraph('RA mais concentrada', cel), Paragraph(f'{por_ra[0][0]} ({por_ra[0][1]:,} iniciativas)'.replace(',', '.'), cel)],
    [Paragraph('RA menos densa (por município)', cel), Paragraph(f'{por_ra_norm[0][0]} ({num(por_ra_norm[0][4])}/município)', cel)],
    [Paragraph('Maturidade média de infraestrutura (municipal)', cel),
     Paragraph(f'{MEDIA_MAT} de 4 serviços', cel)],
    [Paragraph('Municípios com a cadeia completa', cel),
     Paragraph(f'{DIST[4]} de {N_MUN}', cel)],
    [Paragraph('Maturidade das iniciativas (ideia/piloto/operação)', cel),
     Paragraph('não disponível — ver limitações', cel)],
    [Paragraph('Impacto estimado (resíduos evitados)', cel), Paragraph('não disponível — ver limitações', cel)],
]
tbl_kpi = Table(kpi_dados, colWidths=[10*cm, 6*cm])
tbl_kpi.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), VERDE_MED),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F5F5')]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(tbl_kpi)

P('Limitações metodológicas', h1)
P('— <b>Três naturezas de dado, três graus de confiança</b>: a CETESB é fiscalização (vistoria no '
  'aterro) e é o dado mais firme; o SINISA é declaração do município e erra — em 139 municípios '
  '(21,6%) a massa declarada diverge mais de 2× da medida pela CETESB; o SINIR é declaração da '
  'própria cooperativa, com 12 das 212 informando quilo como tonelada. Cada número deste '
  'documento diz de onde vem.', item)
P('— <b>Disposição inadequada do SINISA não foi usada</b>: em 33 municípios ela marca 50% ou mais '
  'enquanto a CETESB dá ao mesmo aterro nota 8,0 ou mais. A hipótese de serem municípios que '
  'dispõem fora do território foi testada e não explica a divergência. Sem explicação, o '
  'indicador ficou fora do mapa e das conclusões.', item)
P('— <b>Iniciativa pública, ONG e academia</b> seguem sem representação: o SINIR cobre as '
  'cooperativas de catadores, mas FIESP/CIESP e universidades não publicam dado estruturado '
  '(item 6 do escopo).', item)
P('— <b>Maturidade e impacto</b> (ideia/piloto/operação/escala; resíduos evitados, empregos, '
  'receita) não são informações que o cadastro de CNPJ ou o registro da ANEEL contêm — exigem '
  'fonte primária (questionário, contato direto com as iniciativas) fora do escopo de dados '
  'abertos.', item)
P('— <b>Coleta não é o mesmo que estratégia circular</b>: mantive "Tratamento/disposição" como '
  'categoria à parte das 6 categorias circulares do escopo, em vez de forçar esses CNAEs dentro de '
  '"Reciclagem" — são gestão linear de resíduos. São 540 iniciativas: coleta de resíduos '
  '<i>perigosos</i> (3812-2/00, 214), tratamento e disposição de não-perigosos (3821-1/00, 196), '
  'descontaminação (3900-5/00, 66) e tratamento e disposição de perigosos (3822-0/00, 64). '
  '<b>A coleta de resíduos não-perigosos, porém, ficou em "Reciclagem"</b>: o CNAE 3811-4/00 '
  '(5.893 estabelecimentos) responde por 40% dessa categoria, porque alimenta a cadeia de '
  'reciclagem. Ou seja, "Reciclagem" aqui é a cadeia de recuperação inteira, não só a '
  'transformação final.', item)

SP_(14)
story.append(HRFlowable(width='100%', thickness=0.5, color=colors.HexColor('#CCCCCC'), spaceAfter=6))
P('Documento gerado automaticamente a partir da base georreferenciada do projeto.', rodape)

# a fonte base-14 só cobre cp1252: fora disso o caractere vira outro glifo em silêncio
# (foi assim que um "≥" virou "‡" na versão de julho)
_fora = sorted({c for fl in story if isinstance(fl, Paragraph) for c in fl.text
                if not c.isascii() and _cabe(c) is False})
if _fora:
    raise SystemExit(f'caracteres fora de cp1252: {_fora}')

doc = SimpleDocTemplate(SAIDA, pagesize=A4, topMargin=1.8*cm, bottomMargin=1.6*cm,
                        leftMargin=2*cm, rightMargin=2*cm,
                        title='Análise Estratégica — Mapa de Economia Circular SP',
                        author='SENAC SP')
doc.build(story)
print(f'PDF gerado: {SAIDA}')
