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

# Os três setores da PNRS (Lei 12.305/2010) que o recorte de 10 CNAEs deixava de
# fora e que a ampliação traz de volta.
SETORES_PNRS_RECUPERADOS = ('pneus', 'eletroeletrônicos', 'baterias')


def _conta(arquivo, campo='categoria_iso', filtro=None):
    if not os.path.exists(arquivo):
        return {}
    out = {}
    with open(arquivo, encoding='utf-8') as f:
        for r in csv.DictReader(f):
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
        f'{milhar(REUSO)} de reuso e reparo, {milhar(LOGISTICA_REVERSA)} de logística '
        f'reversa e {milhar(REMANUFATURA)} de remanufatura. Entram no mapa também três '
        f'setores que a PNRS nomeia explicitamente e que o recorte antigo não alcançava: '
        f'pneus, eletroeletrônicos e baterias.'
    )


def paragrafo_criterio():
    return (
        f'Logística reversa e remanufatura entram no mapa principal, como camadas da '
        f'cadeia: a primeira é o elo que faz o material voltar à indústria, a segunda é o '
        f'destino industrial dele. Reuso e reparo ficam em tema próprio, desligado por '
        f'padrão — são {milhar(REUSO)} estabelecimentos, quatro vezes a base de resíduos '
        f'inteira, e tratam do produto em uso, não do resíduo. Nenhum dos dois grupos '
        f'entra no índice de maturidade, que mede especificamente a infraestrutura de '
        f'resíduo sólido.'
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
