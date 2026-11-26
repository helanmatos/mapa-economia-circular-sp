#!/usr/bin/env python3
"""
Extrai do Inventário Estadual de Resíduos Sólidos Urbanos da CETESB (edição 2025,
publicado em 04/11/2026) a massa de RSU gerada por município e o IQR
(Índice de Qualidade de Aterro de Resíduos) de 2024 e 2025.

Fonte: dados_fontes/inv.txt (texto extraído de dados_fontes/inventario.pdf)
Saída: cetesb_rsu_iqr.csv

POR QUE O PARSER RECORTA O ANEXO ANTES DE LER
---------------------------------------------
O PDF tem dois anexos com colunas quase iguais:
  - ENQUADRAMENTO ... IQR DE 2024 A 2025  -> MUNICÍPIO|AGÊNCIA|UGRHI|RSU|IQR|IQR
  - CONDIÇÕES DAS ESTAÇÕES DE TRANSBORDO (IQT) -> igual, mas SEM a coluna RSU
Ler o arquivo todo faz o segundo anexo entrar como se seus IQTs fossem massa de
RSU: foi assim que duas tentativas anteriores fecharam 20% acima do oficial.
Recortando o bloco certo primeiro, o casamento de campo pode ser frouxo o
bastante para aceitar as variações reais da tabela sem risco de contaminação.

DOIS CUIDADOS QUE JÁ CAUSARAM ERRO
----------------------------------
1. UM MUNICÍPIO PODE TER MAIS DE UMA LINHA (aterros/agências diferentes). São
   Paulo tem duas: 7.000,00 + 4.553,47 = 11.553,47 t/dia. Pegar só a primeira
   subestimava a capital em 39%. Por isso SOMAMOS as linhas por município.
2. O TOTAL É VALIDADO contra o número que o próprio PDF declara (TOTAL_OFICIAL).
   Esse número existe para conferência; sem usá-lo, uma soma errada "parece
   plausível" e passa. A validação roda a cada execução e falha alto.
"""
import csv
import re
import sys
from collections import defaultdict

from enriquece import chave

FONTE = 'dados_fontes/inv.txt'
SAIDA = 'cetesb_rsu_iqr.csv'
MUNICIPIOS_RA = 'municipios_regiao_administrativa.csv'

# Total de RSU gerado no estado declarado no próprio Inventário (t/dia), 2025.
TOTAL_OFICIAL = 41083.03
# Tolerância da validação. O texto extraído de PDF é imperfeito, então exigir
# igualdade exata seria falso rigor; 2% é folga suficiente para isso e estreito
# o bastante para pegar contaminação de outro anexo (as tentativas erradas
# davam +20%).
TOLERANCIA = 0.02

# Marcadores que delimitam o anexo certo.
INICIO_ANEXO = 'ENQUADRAMENTO DOS MUNICÍPIOS DO ESTADO SÃO PAULO, EM ORDEM ALFABÉTICA'
FIM_ANEXO = 'IQT'

DECIMAL = re.compile(r'[\d.]*\d,\d+')
# o hífen é obrigatório no padrão: ARCO-ÍRIS, EMBU-GUAÇU e PARIQUERA-AÇU ficavam
# de fora sem ele
NOME = re.compile(r"[A-ZÁ-Ú][A-ZÁ-Ú'\.\- ]{2,39}")
UGRHI = re.compile(r'\d{1,2}')
# a nota de IQR vem como '9,5' ou como inteiro '10' (nota máxima)
NOTA = re.compile(r'\d{1,2}(,\d+)?')
# palavras em caixa alta que são cabeçalho de página, nunca fragmento de nome
CABECALHO = {'MUNICÍPIO', 'AGÊNCIA', 'AMBIENTAL', 'UGRHI', 'RSU', 'IQR', 'ENQUADRAMENTO',
             'DISPÕEM EM', 'LI', 'LO', 'TOTAL'}


def numero(x):
    """'1.234,56' -> 1234.56 (separador de milhar brasileiro)."""
    return float(x.replace('.', '').replace(',', '.'))


def nota_iqr(x):
    """Lê um campo de IQR. Devolve None quando o campo não é uma nota.

    O IQR pode estar ausente: o próprio Inventário avisa que municípios que
    dispuseram em outros estados não foram enquadrados (Andradina, Aramina,
    Arapeí, Bananal, Igarapava, Mirandópolis e Ribeira em 2025). Como o split
    por espaços colapsa colunas vazias, nesses casos o campo seguinte ao RSU é
    o texto de destino ('D - Uberaba - MG') ou um traço, não uma nota.
    """
    return numero(x) if NOTA.fullmatch(x) else None


def recorta_anexo():
    """Devolve as linhas do anexo de RSU, numeradas como no arquivo original."""
    linhas = open(FONTE, encoding='utf-8').read().splitlines()
    inicio = next(i for i, l in enumerate(linhas) if INICIO_ANEXO in l)
    fim = next(i for i, l in enumerate(linhas[inicio:], inicio) if FIM_ANEXO in l)
    return list(enumerate(linhas[inicio:fim], inicio + 1)), inicio + 1, fim


def le_linhas(bloco):
    """Varre o anexo e devolve as linhas que casam com a assinatura.

    A assinatura obrigatória é MUNICÍPIO | AGÊNCIA | UGRHI | RSU. Os dois IQRs
    são opcionais porque podem vir ausentes (ver nota_iqr).

    COSTURA DE NOME QUEBRADO: a coluna de município é estreita, então nome longo
    ocupa duas ou três linhas e os dados aparecem na linha seguinte, sem nome:

        EUCLIDES DA CUNHA
        PAULISTA
                        Pres. Prudente   22   3,43   7,5   8,7

    Sem costurar, esses municípios somem da extração (eram 4: Euclides da Cunha
    Paulista, Mirante do Paranapanema, Santa Rita do Passa Quatro e Santo
    Antônio do Aracanguá). Guardamos o fragmento e usamos quando vem a linha de
    dados órfã.
    """
    achados = []
    pendente = []
    for n, linha in bloco:
        campos = [c.strip() for c in re.split(r'\s{2,}', linha.rstrip()) if c.strip()]
        if not campos:
            continue

        achou = False
        if len(campos) >= 4:
            # a tabela pode aparecer deslocada na linha do PDF: procuramos a
            # assinatura em qualquer posição, não só no início
            for i in range(len(campos) - 3):
                nome, _agencia, ugrhi, rsu = campos[i:i + 4]
                if not (NOME.fullmatch(nome) and UGRHI.fullmatch(ugrhi)
                        and DECIMAL.fullmatch(rsu)):
                    continue
                achados.append(registro(n, nome, ugrhi, rsu, campos[i + 4:]))
                achou = True
                break
        if achou:
            pendente = []
            continue

        # linha de dados órfã: começa pela agência, sem o município
        if (pendente and len(campos) >= 3 and UGRHI.fullmatch(campos[1])
                and DECIMAL.fullmatch(campos[2])):
            achados.append(registro(n, ' '.join(pendente), campos[1], campos[2],
                                    campos[3:]))
            pendente = []
            continue

        # fragmento de nome: linha só com texto em caixa alta e nada numérico
        if (len(campos) == 1 and NOME.fullmatch(campos[0])
                and campos[0] not in CABECALHO):
            pendente.append(campos[0])
        else:
            pendente = []
    return achados


def registro(n, nome, ugrhi, rsu, resto):
    notas = [nota_iqr(c) for c in resto[:2]] + [None, None]
    return {'linha': n, 'nome': nome, 'ugrhi': int(ugrhi), 'rsu': numero(rsu),
            'iqr_2024': notas[0], 'iqr_2025': notas[1],
            'dispoe_em': destino(resto[2:])}


def destino(campos):
    """Lê a coluna 'DISPÕEM EM': onde o município deposita o resíduo.

    Vem como 'D - Guatapará - A.P.' (aterro particular em outro município) ou
    'D - Uberaba - MG' (fora do estado), e fica vazia quando o município dispõe
    no próprio território. O texto extraído do PDF intercala glifos de fonte
    simbólica (as marcas das colunas LI e LO), que descartamos.
    """
    for c in campos:
        c = c.strip()
        if c.startswith('D - '):
            return c[4:].strip()
    return ''


def agrupa(achados):
    """Soma o RSU das várias linhas de um mesmo município e consolida o IQR.

    O IQR é por aterro, não por município. Quando há mais de um, usamos a MÉDIA
    PONDERADA pela massa — é o que representa a qualidade da destinação do
    município como um todo.
    """
    vazio = lambda: {'rsu': 0.0, 'linhas': 0, 'iqr': {2024: [], 2025: []},
                     'ugrhi': None, 'nome': None, 'dispoe': []}
    por_municipio = defaultdict(vazio)
    # DEDUPLICAÇÃO: quando duas linhas do mesmo município trazem massa IDÊNTICA,
    # é o mesmo fluxo listado uma vez por destino, não duas parcelas. Praia Grande
    # aparece com 165,33 t/dia para Mauá e 165,33 para Santos — somar dobraria o
    # município. Quando as massas DIFEREM (São Paulo 7.000,00 + 4.553,47 em duas
    # agências; São Sebastião 39,79 + 26,53 em dois aterros) são parcelas reais e
    # a soma é o número certo.
    vistos = set()
    unicos = []
    for a in achados:
        assinatura = (chave(a['nome']), a['rsu'])
        if assinatura in vistos:
            continue
        vistos.add(assinatura)
        unicos.append(a)
    descartadas = len(achados) - len(unicos)
    if descartadas:
        print(f'  linhas de massa repetida descartadas: {descartadas}')

    for a in unicos:
        m = por_municipio[chave(a['nome'])]
        m['nome'] = m['nome'] or a['nome']
        m['ugrhi'] = m['ugrhi'] or a['ugrhi']
        m['rsu'] += a['rsu']
        m['linhas'] += 1
        if a['dispoe_em'] and a['dispoe_em'] not in m['dispoe']:
            m['dispoe'].append(a['dispoe_em'])
        for ano in (2024, 2025):
            if a[f'iqr_{ano}'] is not None:
                m['iqr'][ano].append((a[f'iqr_{ano}'], a['rsu']))
    return por_municipio


def fora_do_municipio(chave_mun, destinos):
    """O município manda o resíduo para fora do próprio território?

    NÃO basta o campo 'DISPÕEM EM' estar preenchido. Adamantina aparece como
    'D - Adamantina - A.P.': dispõe no PRÓPRIO município, num aterro particular
    em vez de um municipal. Tratar todo destino preenchido como "fora" inflava a
    contagem — era 371 municípios contra o número real.
    """
    for d in destinos:
        local = d.split(' - ')[0].strip()
        if chave(local) != chave_mun:
            return True
    return False


def media_ponderada(pares):
    if not pares:
        return None
    peso = sum(p for _, p in pares)
    if peso == 0:
        return sum(v for v, _ in pares) / len(pares)
    return sum(v * p for v, p in pares) / peso


def main():
    bloco, inicio, fim = recorta_anexo()
    print(f'  anexo de RSU:     linhas {inicio}-{fim} do texto extraído')
    achados = le_linhas(bloco)
    por_municipio = agrupa(achados)
    total = sum(m['rsu'] for m in por_municipio.values())

    desvio = (total - TOTAL_OFICIAL) / TOTAL_OFICIAL
    print(f'  linhas casadas:   {len(achados)}')
    print(f'  municípios:       {len(por_municipio)}')
    print(f'  RSU somado:       {total:,.2f} t/dia')
    print(f'  RSU oficial:      {TOTAL_OFICIAL:,.2f} t/dia')
    print(f'  desvio:           {desvio:+.2%}')

    if abs(desvio) > TOLERANCIA:
        print(f'\n  ERRO: desvio acima da tolerância de {TOLERANCIA:.0%}.')
        print('  O parser provavelmente pegou linhas de outro anexo do PDF ou')
        print('  perdeu um bloco inteiro. NÃO use este CSV sem investigar.')
        return 1

    oficiais = {}
    with open(MUNICIPIOS_RA, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            oficiais[chave(r['municipio'])] = r

    sobrando = [k for k in por_municipio if k not in oficiais]
    faltando = [k for k in oficiais if k not in por_municipio]
    casados = len(por_municipio) - len(sobrando)
    print(f'\n  casados com a base de RA: {casados}/{len(por_municipio)}')
    if sobrando:
        print(f'  nomes não reconhecidos:   {sorted(sobrando)}')
    print(f'  municípios sem dado:      {len(faltando)}')
    if faltando:
        print(f'    {sorted(faltando)}')

    multi = sorted((m['linhas'], k) for k, m in por_municipio.items() if m['linhas'] > 1)
    print(f'\n  municípios com mais de uma linha: {len(multi)}')
    for n, k in reversed(multi[-5:]):
        print(f'    {k}: {n} linhas, {por_municipio[k]["rsu"]:,.2f} t/dia')

    sem_iqr = sum(1 for m in por_municipio.values() if not m['iqr'][2025])
    print(f'  municípios sem IQR 2025: {sem_iqr}')
    fora = sum(1 for k, m in por_municipio.items()
               if fora_do_municipio(k, m['dispoe']))
    print(f'  municípios que dispõem fora do próprio território: {fora} '
          f'({fora / len(por_municipio):.1%})')

    with open(SAIDA, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['municipio', 'municipio_norm', 'regiao_administrativa',
                    'ugrhi', 'rsu_t_dia', 'iqr_2024', 'iqr_2025',
                    'dispoe_em', 'dispoe_fora_do_municipio', 'linhas_inventario'])
        for k in sorted(por_municipio):
            m = por_municipio[k]
            of = oficiais.get(k)
            v24 = media_ponderada(m['iqr'][2024])
            v25 = media_ponderada(m['iqr'][2025])
            w.writerow([
                of['municipio'] if of else m['nome'], k,
                of['regiao_administrativa'] if of else '',
                m['ugrhi'], f"{m['rsu']:.2f}",
                f'{v24:.2f}' if v24 is not None else '',
                f'{v25:.2f}' if v25 is not None else '',
                ' | '.join(m['dispoe']),
                'sim' if fora_do_municipio(k, m['dispoe']) else '',
                m['linhas'],
            ])
    print(f'\n  -> {SAIDA}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
