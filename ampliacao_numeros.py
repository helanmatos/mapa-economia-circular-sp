#!/usr/bin/env python3
"""Números da ampliação de 21/11/2026, numa fonte só.

POR QUE ESTE MÓDULO EXISTE
--------------------------
A correção da ampliação precisa aparecer no README e nos três PDFs. Quatro
documentos citando os mesmos números à mão é precisamente como este projeto já
errou: a base publicada saiu com 10.509 de 15.371 estabelecimentos e os textos
seguiram repetindo o número velho em lugares diferentes por semanas.

Então os números são contados aqui, do CSV, e os documentos importam. Se a base
mudar, os quatro textos mudam juntos ou nenhum muda.

O QUE FOI CORRIGIDO
-------------------
Até 21/11/2026 os três documentos afirmavam que Reuso, Remanufatura e Logística
reversa apareciam com zero porque "nenhuma dessas 3 categorias tem CNAE próprio
na Receita Federal". Isso foi conferido contra a tabela oficial de CNAEs (arquivo
Cnaes.zip dos Dados Abertos do CNPJ, edição 2026-09-14) e está errado: as três
têm código próprio.

O que havia era um recorte de 10 CNAEs que cobria apenas a cadeia de resíduo
sólido — uma das seis categorias da ISO 59000. A ausência era do recorte, não da
fonte. Ver cnaes_circulares.py para onde a nova linha de inclusão foi traçada.
"""
import csv
import os

from cnaes_circulares import TODOS as _CNAES_TODOS

# Quantos CNAEs a lista tem HOJE. Era literal "28" na prosa, num módulo cujo
# propósito declarado é não ter número à mão — e ficou errado em 26/11/2026,
# quando reparação de bicicletas (9529-1/04) saiu do recorte.
N_CNAES = len(_CNAES_TODOS)

BASE = 'empresas_sp_ampliacao_20260914.csv'
ENRIQUECIDO = 'empresas_sp_ampliacao_enriquecido.csv'

# Os setores da PNRS (Lei 12.305/2010) que o recorte de 10 CNAEs deixava de fora
# e que a ampliação traz de volta.
#
# ERA ('pneus', 'eletroeletrônicos', 'baterias'). Eletroeletrônicos saiu em
# 29/11/2026: os dois CNAEs que sustentavam esse setor (9512-6/00 e 9521-5/00)
# eram reparação, e a divisão 95 saiu do recorte por decisão de escopo. Mantê-lo
# na lista faria os quatro documentos afirmarem uma cobertura que o mapa não tem.
SETORES_PNRS_RECUPERADOS = ('pneus', 'baterias')


def _conta(arquivo, campo='categoria_iso', filtro=None):
    """Conta por categoria, SEMPRE dentro do recorte vigente de CNAEs.

    O filtro por `_CNAES_TODOS` é obrigatório e foi acrescentado em 29/11/2026,
    depois de um defeito real: este módulo importava `TODOS` e o usava apenas
    para `len()`, enquanto a contagem lia o CSV inteiro. O CSV é a extração de
    21/11/2026 e continua trazendo os CNAEs que saíram do recorte depois dele
    (reparação de bicicletas em 26/11, a divisão 95 inteira em 29/11). Resultado:
    os documentos imprimiam 58.684 de reuso enquanto o app mostrava 14.211 — a
    divergência exata que este módulo existe para impedir.

    Quem manda no recorte é cnaes_circulares.TODOS; o CSV é só o estoque.
    """
    if not os.path.exists(arquivo):
        return {}
    out = {}
    with open(arquivo, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if (r.get('cnae_principal') or '') not in _CNAES_TODOS:
                continue
            if filtro and not filtro(r):
                continue
            k = r.get(campo) or ''
            out[k] = out.get(k, 0) + 1
    return out


POR_CATEGORIA = _conta(BASE)
TOTAL = sum(POR_CATEGORIA.values())

REUSO = POR_CATEGORIA.get('Reuso', 0)
LOGISTICA_REVERSA = POR_CATEGORIA.get('Logística reversa', 0)
REMANUFATURA = POR_CATEGORIA.get('Remanufatura', 0)
NO_MAPA_PRINCIPAL = LOGISTICA_REVERSA + REMANUFATURA

# com coordenada, ou seja, o que efetivamente aparece no mapa
_MAPEADO = _conta(ENRIQUECIDO, filtro=lambda r: (r.get('latitude') or '') != '')
MAPEADO_TOTAL = sum(_MAPEADO.values())
MAPEADO_REUSO = _MAPEADO.get('Reuso', 0)
MAPEADO_PRINCIPAL = (_MAPEADO.get('Logística reversa', 0)
                     + _MAPEADO.get('Remanufatura', 0))

# CNAE deixado de fora de propósito, com a evidência que sustenta a decisão
EXCLUIDO_CNAE = '9511-8/00'
EXCLUIDO_N = 55_913
EXCLUIDO_PCT_REPARO = 2.8
EXCLUIDO_PCT_TI = 34.6


def milhar(n):
    """Formata o milhar sem tocar na pontuação do texto ao redor."""
    return f'{n:,}'.replace(',', '.')


def paragrafo_correcao():
    """Texto da correção, para os documentos não reescreverem cada um o seu."""
    return (
        'As seis categorias circulares da ISO 59000 <b>têm</b> CNAE próprio na Receita '
        'Federal. Versões anteriores deste relatório afirmavam o contrário para Reuso, '
        'Remanufatura e Logística reversa, e tratavam a ausência delas como achado '
        'estrutural da fonte. A afirmação foi conferida contra a tabela oficial de CNAEs '
        'em 21/11/2026 e não se sustenta: o que havia era um recorte de 10 códigos que '
        'cobria apenas a cadeia de resíduo sólido. A ausência era do recorte.'
    )


def paragrafo_resultado():
    return (
        f'Ampliada a lista para {N_CNAES} CNAEs, as três categorias somam '
        f'<b>{milhar(TOTAL)} estabelecimentos</b> em São Paulo: '
        f'{milhar(REUSO)} de reuso, {milhar(LOGISTICA_REVERSA)} de logística '
        f'reversa e {milhar(REMANUFATURA)} de remanufatura. Entram no mapa também '
        f'setores que a PNRS nomeia explicitamente e que o recorte antigo não alcançava: '
        f'{" e ".join(SETORES_PNRS_RECUPERADOS)}.'
    )


def paragrafo_criterio():
    return (
        f'Logística reversa e remanufatura entram no mapa principal, como camadas da '
        f'cadeia: a primeira é o elo que faz o material voltar à indústria, a segunda é o '
        f'destino industrial dele. Reuso fica em tema próprio, desligado por '
        f'padrão — são {milhar(REUSO)} estabelecimentos de comércio de usados e de peças '
        f'recuperadas, e tratam do produto que volta a circular, não do resíduo. Nenhum '
        f'dos dois grupos entra no índice de maturidade, que mede especificamente a '
        f'infraestrutura de resíduo sólido.'
    )


def paragrafo_corte_reparo():
    """O corte da divisão 95, em 29/11/2026. Fonte única para os quatro documentos.

    Os números aqui são do estado ANTERIOR da camada e por isso são literais: eles
    descrevem um recorte que não existe mais e que, portanto, não se pode recontar
    a partir do recorte vigente. Ficam auditáveis em cnaes_circulares.REPARO_FORA.
    """
    return (
        f'A camada de reuso teve {milhar(58647)} pontos até 29/11/2026, porque incluía '
        f'a divisão 95 do CNAE — reparação de objetos pessoais e domésticos: oficinas de '
        f'conserto de calçados, relógios, jóias, móveis, eletroeletrônicos e '
        f'equipamentos de comunicação. Eram {milhar(44436)} estabelecimentos, 75,8% da '
        f'camada. <b>Saíram por decisão de escopo.</b> O documento de escopo foi medido '
        f'palavra por palavra: "reuso" aparece cinco vezes, inclusive na lista de '
        f'categorias sugeridas e no pedido de "% por tipo"; reparo, reparação, conserto, '
        f'manutenção, oficina e usado não aparecem nenhuma vez. Tecnicamente a inclusão '
        f'se sustentava — reparar é R4 no esquema dos 9R —, então a exclusão é de '
        f'escopo, não de dado, e é reversível em duas linhas de código. O que ficou é a '
        f'outra ponta da estratégia Reuso: {milhar(REUSO)} estabelecimentos que '
        f'recolocam o produto em circulação. Custo registrado do corte: '
        f'{milhar(29554)} dos {milhar(44436)} eram o setor Eletroeletrônicos da PNRS, '
        f'que deixa de ter CNAE próprio no mapa; a categoria Logística reversa não foi '
        f'afetada, porque tem códigos próprios de atacado de sucata.'
    )


def paragrafo_exclusao():
    return (
        f'Um CNAE ficou de fora por decisão explícita: o {EXCLUIDO_CNAE} (reparação e '
        f'manutenção de computadores e periféricos), com {milhar(EXCLUIDO_N)} '
        f'estabelecimentos — sozinho, 40% de tudo que a extração ampliada trouxe. Na '
        f'amostra com nome fantasia preenchido, apenas {str(EXCLUIDO_PCT_REPARO).replace(".", ",")}% '
        f'mencionam conserto ou assistência técnica, contra '
        f'{str(EXCLUIDO_PCT_TI).replace(".", ",")}% que mencionam consultoria, sistemas, '
        f'software ou tecnologia. Incluí-lo inflaria a economia circular paulista com '
        f'prestador de serviço de TI. Os CNAEs vizinhos não têm esse problema e por isso '
        f'ficaram. A decisão está registrada no código e é revisável.'
    )


if __name__ == '__main__':
    print(f'ampliação: {milhar(TOTAL)} estabelecimentos')
    for k, v in sorted(POR_CATEGORIA.items(), key=lambda x: -x[1]):
        print(f'   {k:<22}{milhar(v):>8}')
    print(f'\nno mapa principal: {milhar(NO_MAPA_PRINCIPAL)}')
    print(f'tema próprio:      {milhar(REUSO)}')
    if MAPEADO_TOTAL:
        print(f'\ncom coordenada: {milhar(MAPEADO_TOTAL)} de {milhar(TOTAL)} '
              f'({100 * MAPEADO_TOTAL / TOTAL:.1f}%)')
        print(f'   no mapa principal: {milhar(MAPEADO_PRINCIPAL)}')
        print(f'   no tema de reuso:  {milhar(MAPEADO_REUSO)}')
    else:
        print('\n(ainda sem o enriquecido — geocodificação pendente)')
    for nome, fn in (('CORREÇÃO', paragrafo_correcao), ('RESULTADO', paragrafo_resultado),
                     ('CRITÉRIO', paragrafo_criterio), ('EXCLUSÃO', paragrafo_exclusao)):
        print(f'\n--- {nome} ---\n{fn()}')
