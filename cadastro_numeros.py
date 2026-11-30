#!/usr/bin/env python3
"""Estatísticas cadastrais do recorte VIGENTE, numa fonte só.

POR QUE ESTE MÓDULO EXISTE
--------------------------
O arquivo `cadastro_empresas_20260914.csv` tem uma linha por `cnpj_basico` e
cobre a EXTRAÇÃO INTEIRA — 83.338 empresas, incluindo os CNAEs que saíram do
recorte depois dela (reparação de bicicletas em 26/11/2026 e a divisão 95
inteira em 29/11/2026). Ele é o estoque, não o recorte.

Até 30/11/2026 os quatro documentos e o README liam esse arquivo inteiro e
publicavam o resultado como se fosse o perfil da base do mapa. Não era. Os
números divergiam assim:

    afirmado (83.338)        medido no recorte vigente (37.356)
    99,5% privadas           98,9%
    92,7% microempresas      87,5%
    83,8% capital até 50 mil 75,3%
    356 cooperativas         355  (e 1,0% do universo, não 0,4%)
    66 do terceiro setor     64
    1 falso positivo de      0 — o único achado era um CNAE 9529105,
      academia em 83.338       que saiu justamente no corte da divisão 95
    553 e-mails maismei      219

Nenhum desses erros tinha sintoma: o código rodava, o PDF saía, e o número
estava errado. É o mesmo defeito que `ampliacao_numeros._conta` já corrigiu do
seu lado — ler o CSV inteiro quando quem manda no recorte é
`cnaes_circulares.TODOS`.

REGRA
-----
Quem manda no recorte é `cnaes_circulares.TODOS`. O CSV é só o estoque. Todo
número cadastral publicado sai daqui, apurado, nunca de um literal no texto.
"""
import csv
import os

from cnaes_circulares import TODOS as _TODOS, REUSO as _REUSO

ARQ_CADASTRO = 'cadastro_empresas_20260914.csv'
ARQ_RESIDUOS = 'empresas_sp_circular_enriquecido.csv'
ARQ_AMPLIACAO = 'empresas_sp_ampliacao_enriquecido.csv'

# A extração bruta de onde o cadastro foi montado. Só aparece em texto quando o
# assunto é a LIMPEZA de CPF, que roda na origem, antes do recorte — ver
# CPF_REMOVIDOS. Nunca use este número como tamanho da base do mapa.
N_EXTRACAO_BRUTA = 83_338

# Empresas cuja razão social trazia CPF embutido e foi limpa em
# tipo_organizacao.razao_social_publica. Literal porque a limpeza acontece na
# ORIGEM, sobre a extração inteira, e o arquivo bruto de EMPRESAS da Receita não
# fica versionado no repositório — não há como recontar a partir do que sobrou.
# Medido na edição de 14/09/2026. É uma afirmação sobre a limpeza, não sobre a
# base publicada; o texto tem de deixar isso explícito.
CPF_REMOVIDOS = 17_285


def _le(arquivo, filtra_recorte, so_reuso=False, so_mapeados=False):
    """Linhas de um CSV de estabelecimento, dentro do recorte vigente."""
    if not os.path.exists(arquivo):
        return []
    out = []
    with open(arquivo, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            cnae = r.get('cnae_principal') or ''
            if filtra_recorte and cnae not in _TODOS:
                continue
            if so_reuso and cnae not in _REUSO:
                continue
            if so_mapeados and not (r.get('latitude') or ''):
                continue
            out.append(r)
    return out


# O universo: resíduos (o núcleo, já recortado na origem) mais a ampliação
# filtrada pelo recorte vigente.
_RES = _le(ARQ_RESIDUOS, filtra_recorte=False)
_AMP = _le(ARQ_AMPLIACAO, filtra_recorte=True)

N_ESTABELECIMENTOS = len(_RES) + len(_AMP)

_BASICOS = {r['cnpj_basico'] for r in _RES} | {r['cnpj_basico'] for r in _AMP}

_CAD = {}
if os.path.exists(ARQ_CADASTRO):
    with open(ARQ_CADASTRO, encoding='utf-8') as f:
        _CAD = {r['cnpj_basico']: r for r in csv.DictReader(f)}

_UNI = [_CAD[b] for b in _BASICOS if b in _CAD]

N_EMPRESAS = len(_UNI)

# Quantas dessas empresas entram no universo SÓ por causa da camada de reuso.
# Importa porque o relatório de entrega afirma, numa caixa de destaque, que a
# camada "não entra em número publicado nenhum" — e este bloco cadastral é
# justamente a exceção. O número dá ao texto como dizer isso com precisão em vez
# de recuar para uma generalidade.
_B_REUSO = {r['cnpj_basico'] for r in _AMP
            if (r.get('cnae_principal') or '') in _REUSO}
_B_RESTO = ({r['cnpj_basico'] for r in _RES}
            | {r['cnpj_basico'] for r in _AMP
               if (r.get('cnae_principal') or '') not in _REUSO})
SO_REUSO = len(_B_REUSO - _B_RESTO)

# O perfil SEM a camada de reuso, para o texto poder dizer o tamanho do efeito
# dela em vez de afirmar genericamente que "quase não muda" — que foi medido e é
# falso: a fatia de microempresas cai 5,2 pontos. O comércio de usados é ainda
# mais micro que a cadeia de resíduo, e isso é informação, não ressalva.
_UNI_SEM_REUSO = [_CAD[b] for b in _B_RESTO if b in _CAD]
N_EMPRESAS_SEM_REUSO = len(_UNI_SEM_REUSO)
MICRO_SEM_REUSO = sum(1 for r in _UNI_SEM_REUSO
                      if (r.get('porte') or '') == 'Microempresa')


def _conta(campo, valor):
    return sum(1 for r in _UNI if (r.get(campo) or '') == valor)


def pct(n, total=None):
    """Percentual com vírgula decimal, pronto para o texto."""
    total = N_EMPRESAS if total is None else total
    if not total:
        return '0,0%'
    return f'{100 * n / total:.1f}'.replace('.', ',') + '%'


PRIVADAS = _conta('tipo_organizacao', 'Privada')
COOPERATIVAS = _conta('tipo_organizacao', 'Cooperativa')
TERCEIRO_SETOR = _conta('tipo_organizacao', 'Terceiro setor')
PUBLICAS = _conta('tipo_organizacao', 'Pública')
PESSOA_FISICA = _conta('tipo_organizacao', 'Pessoa física')

MICROEMPRESAS = _conta('porte', 'Microempresa')
PEQUENO_PORTE = _conta('porte', 'Empresa de pequeno porte')
DEMAIS_PORTE = _conta('porte', 'Demais')

CAPITAL_ATE_50K = _conta('faixa_capital', 'até R$ 50 mil')

# Heurística de academia por razão social. Zero no recorte vigente: o único
# achado da extração inteira era CNAE 9529105 (reparação de bicicletas), que
# saiu do recorte. Sem ele, a busca por razão social não encontra nada — o que
# reforça a conclusão, em vez de enfraquecê-la.
ACADEMIA = sum(1 for r in _UNI if (r.get('e_academia') or '') == 'sim')


# Preenchimento do popup. Até 30/11/2026 o relatório de entrega apurava o nome
# fantasia só sobre empresas_sp_circular_enriquecido.csv — 15.371 linhas, 40% da
# base — e publicava o resultado (79%) numa frase que dizia "dos
# estabelecimentos", ao lado de outra que citava os 38.167 da base. Dois
# denominadores diferentes na mesma página. Sobre a base inteira são 74%.
SEM_FANTASIA = sum(1 for r in _RES + _AMP
                   if not (r.get('nome_fantasia') or '').strip())
RAZAO_SOCIAL_PREENCHIDA = sum(1 for r in _RES + _AMP
                              if (r.get('razao_social') or '').strip())


def _dominio(r):
    e = (r.get('email') or '').strip().lower()
    return e.split('@')[-1] if '@' in e else ''


DOMINIO_CONTADOR = 'maismei.com.br'
EMAILS_CONTADOR = sum(1 for r in _RES + _AMP if _dominio(r) == DOMINIO_CONTADOR)

# ------------------------------------------------- geocodificação da camada
_REUSO_MAPA = _le(ARQ_AMPLIACAO, filtra_recorte=True, so_reuso=True,
                  so_mapeados=True)
REUSO_NO_MAPA = len(_REUSO_MAPA)


def _por_status(*prefixos):
    return sum(1 for r in _REUSO_MAPA
               if (r.get('geocode_status') or '').startswith(prefixos))


REUSO_POR_LOGRADOURO = _por_status('logradouro')
REUSO_POR_CEP = _por_status('cep')


def milhar(n):
    return f'{n:,}'.replace(',', '.')


# ----------------------------------------------------------- parágrafos prontos
def paragrafo_tipo_porte():
    """Perfil cadastral da base. Fonte única para os quatro documentos."""
    return (
        f'Cruzados os dois, o resultado é um achado em si: <b>{pct(PRIVADAS)} são '
        f'empresas privadas e {pct(MICROEMPRESAS)} são microempresas</b>, com '
        f'{pct(CAPITAL_ATE_50K)} declarando capital social de até R$ 50 mil. A '
        f'economia circular formal de São Paulo é micro e privada, não uma rede de '
        f'cooperativas nem de programas públicos: as cooperativas existem '
        f'({milhar(COOPERATIVAS)}, forma jurídica da maioria das organizações de '
        f'catadores), mas são {pct(COOPERATIVAS)} do universo formal; o terceiro '
        f'setor são {TERCEIRO_SETOR} organizações e o poder público, {PUBLICAS}.'
    )


def paragrafo_academia():
    """A ausência de academia, com o número do recorte vigente."""
    return (
        f'A natureza jurídica não tem código para "universidade" — a USP é autarquia '
        f'estadual, a Unesp e a Unicamp são fundações públicas, os mesmos códigos de '
        f'qualquer órgão. Buscar por razão social nas '
        f'{milhar(N_EMPRESAS)} empresas da base não encontra <b>nenhuma</b>. O motivo '
        f'é simples: universidade não se cadastra com CNAE de resíduo nem de comércio '
        f'de usados. Mapear academia exige outra fonte — o Diretório de Grupos de '
        f'Pesquisa do CNPq, por exemplo.'
    )


def paragrafo_cpf():
    """A remoção de CPF. Diz sobre QUE universo cada número fala."""
    return (
        f'O MEI não tem nome empresarial: a Receita monta a razão social juntando o '
        f'nome da pessoa ao seu CPF. A limpeza roda na origem, sobre a extração '
        f'inteira da Receita — {milhar(CPF_REMOVIDOS)} das '
        f'{milhar(N_EXTRACAO_BRUTA)} empresas extraídas em 14/09/2026 '
        f'({pct(CPF_REMOVIDOS, N_EXTRACAO_BRUTA)}) tinham CPF embutido —, antes de '
        f'qualquer recorte, para que o CPF não chegue a existir em nenhum arquivo '
        f'derivado. Como o mapa é público e os CSVs são versionados no repositório, '
        f'ele sairia nas duas pontas. Nada de valor analítico se perde: o '
        f'estabelecimento continua identificado pelo CNPJ, que é dado público de '
        f'pessoa jurídica.'
    )


def paragrafo_email_contador():
    return (
        f'O e-mail do MEI quase nunca é dele: é do contador. O domínio '
        f'{DOMINIO_CONTADOR} sozinho aparece em {milhar(EMAILS_CONTADOR)} dos '
        f'{milhar(N_ESTABELECIMENTOS)} estabelecimentos da base.'
    )


def paragrafo_geocodificacao_reuso():
    return (
        f'Dos {milhar(REUSO_NO_MAPA)} pontos do tema Reuso, '
        f'<b>{milhar(REUSO_POR_LOGRADOURO)} ({pct(REUSO_POR_LOGRADOURO, REUSO_NO_MAPA)}) '
        f'foram localizados pelo nome da rua</b> e '
        f'{milhar(REUSO_POR_CEP)} ({pct(REUSO_POR_CEP, REUSO_NO_MAPA)}) pelo CEP, '
        f'que é o ponto de referência da faixa e não o número do imóvel.'
    )


if __name__ == '__main__':
    print(f'universo vigente: {milhar(N_EMPRESAS)} empresas '
          f'({milhar(N_ESTABELECIMENTOS)} estabelecimentos)')
    print(f'  extração bruta de onde veio o cadastro: {milhar(N_EXTRACAO_BRUTA)}')
    print()
    for rot, n in (('privadas', PRIVADAS), ('cooperativas', COOPERATIVAS),
                   ('terceiro setor', TERCEIRO_SETOR), ('públicas', PUBLICAS),
                   ('microempresas', MICROEMPRESAS),
                   ('capital até R$ 50 mil', CAPITAL_ATE_50K),
                   ('academia', ACADEMIA)):
        print(f'   {rot:<24}{milhar(n):>8}  {pct(n):>7}')
    print(f'   {DOMINIO_CONTADOR:<24}{milhar(EMAILS_CONTADOR):>8}')
    print()
    print(f'reuso no mapa: {milhar(REUSO_NO_MAPA)}  '
          f'logradouro {milhar(REUSO_POR_LOGRADOURO)} ({pct(REUSO_POR_LOGRADOURO, REUSO_NO_MAPA)})  '
          f'cep {milhar(REUSO_POR_CEP)} ({pct(REUSO_POR_CEP, REUSO_NO_MAPA)})')
    for nome, fn in (('TIPO E PORTE', paragrafo_tipo_porte),
                     ('ACADEMIA', paragrafo_academia),
                     ('CPF', paragrafo_cpf),
                     ('E-MAIL', paragrafo_email_contador),
                     ('GEOCODIFICAÇÃO', paragrafo_geocodificacao_reuso)):
        print(f'\n--- {nome} ---\n{fn()}')
