#!/usr/bin/env python3
"""Baixa do IBGE o porte industrial de cada município de SP (os "polos industriais").

    python extrai_industria.py

POR QUE O IBGE E NÃO A RECEITA
------------------------------
O mapa precisava responder onde está a indústria, para ler a infraestrutura
circular contra a demanda industrial: quem gera resíduo reciclável em escala e
quem poderia absorver material recuperado.

Contar estabelecimentos industriais na base de CNPJ da Receita exigiria baixar
de novo os ~10 GB de Estabelecimentos (os ZIPs são apagados depois de usados) e
pesaria cada indústria igual — uma metalúrgica de 3 mil funcionários valeria o
mesmo que um MEI de fundo de quintal.

O Cadastro Central de Empresas do IBGE (tabela 9528 do SIDRA) já publica, por
município, PESSOAL OCUPADO na seção C (indústrias de transformação). É estatística
oficial, pondera por emprego e não por registro, e vem numa chamada de API.

SIGILO ESTATÍSTICO — a parte que não pode virar zero
----------------------------------------------------
O IBGE suprime o valor quando poucas empresas num município permitiriam
identificá-las: isso vem como 'X'. Município sob sigilo NÃO é município sem
indústria — e na edição de 2024 são 24 municípios de SP.

Tratá-los como zero pintaria 24 municípios de "sem indústria" por um motivo que
é de confidencialidade, não de economia. Por isso o CSV carrega a coluna `sigilo`
e o mapa precisa distinguir os três casos: tem valor, é zero de fato ('-'), ou
está sob sigilo.
"""
import csv
import json
import sys
import urllib.request

from enriquece import chave

# t/9528   = Unidades locais e pessoal ocupado por seção da CNAE (CEMPRE)
# n6 in n3 35 = todos os municípios dentro do estado de São Paulo
# v/706,707   = número de unidades locais, pessoal ocupado total
# c12762/116910 = seção C, Indústrias de transformação
URL = ('https://apisidra.ibge.gov.br/values/t/9528/n6/in%20n3%2035'
       '/v/706,707/p/last%201/c12762/116910')
SAIDA = 'industria_municipios.csv'
UA = {'User-Agent': 'mapa-economia-circular-sp/1.0 (projeto SENAC SP)'}

MUNICIPIOS_SP = 645
# Faixa de sanidade para o total do estado. Serve só para barrar erro grosseiro
# (recorte errado, seção trocada, ano vazio), não para validar o número em si.
PO_MIN, PO_MAX = 1_500_000, 4_000_000


def baixa():
    req = urllib.request.Request(URL, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode('utf-8'))


def valor(bruto):
    """Converte o valor do SIDRA, preservando a diferença entre zero e sigilo.

    Devolve (numero_ou_None, sob_sigilo). Os códigos do IBGE:
      '-'   zero
      'X'   suprimido por sigilo estatístico
      '..'  não se aplica     '...' indisponível
    """
    t = (bruto or '').strip()
    if t == 'X':
        return None, True
    if t == '-':
        return 0, False
    if t.replace('.', '').isdigit():
        return int(t.replace('.', '')), False
    return None, False


def main():
    dados = baixa()
    if not dados or len(dados) < 2:
        sys.exit('ERRO: SIDRA devolveu resposta vazia')
    linhas = dados[1:]  # a primeira linha é o dicionário de rótulos

    anos = {r['D3N'] for r in linhas}
    if len(anos) != 1:
        sys.exit(f'ERRO: esperava um único ano, veio {sorted(anos)}')
    ano = next(iter(anos))

    por_mun = {}
    for r in linhas:
        cod = r['D1C']
        nome = r['D1N'].removesuffix(' - SP').strip()
        m = por_mun.setdefault(cod, {'codigo_ibge': cod, 'municipio': nome,
                                     'municipio_norm': chave(nome),
                                     'unidades_locais': '', 'pessoal_ocupado': '',
                                     'sigilo': ''})
        v, sigilo = valor(r['V'])
        campo = 'unidades_locais' if r['D2C'] == '706' else 'pessoal_ocupado'
        m[campo] = '' if v is None else v
        if sigilo:
            m['sigilo'] = 'sim'

    if len(por_mun) != MUNICIPIOS_SP:
        sys.exit(f'ERRO: {len(por_mun)} municípios, esperava {MUNICIPIOS_SP}')

    total_po = sum(m['pessoal_ocupado'] for m in por_mun.values()
                   if m['pessoal_ocupado'] != '')
    if not PO_MIN <= total_po <= PO_MAX:
        sys.exit(f'ERRO: pessoal ocupado na indústria em SP = {total_po}, '
                 f'fora da faixa plausível {PO_MIN}–{PO_MAX}. '
                 f'Recorte ou seção da CNAE errados?')

    campos = ['codigo_ibge', 'municipio', 'municipio_norm',
              'unidades_locais', 'pessoal_ocupado', 'sigilo']
    with open(SAIDA, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for m in sorted(por_mun.values(), key=lambda x: x['municipio']):
            w.writerow(m)

    sob_sigilo = [m for m in por_mun.values() if m['sigilo']]
    zeros = [m for m in por_mun.values() if m['pessoal_ocupado'] == 0]
    print(f'{len(por_mun)} municípios (CEMPRE {ano}) -> {SAIDA}')
    print(f'  pessoal ocupado na indústria de transformação: {total_po:,}'
          .replace(',', '.'))
    print(f'  unidades locais industriais: '
          + f"{sum(m['unidades_locais'] for m in por_mun.values() if m['unidades_locais'] != ''):,}"
          .replace(',', '.'))
    print(f'  sob sigilo estatístico (NÃO são zero): {len(sob_sigilo)}')
    print(f'  zero de fato: {len(zeros)}')
    top = sorted((m for m in por_mun.values() if m['pessoal_ocupado'] != ''),
                 key=lambda x: -x['pessoal_ocupado'])[:5]
    print('  maiores polos:')
    for m in top:
        print(f"    {m['municipio'][:30]:<32}"
              + f"{m['pessoal_ocupado']:>9,}".replace(',', '.'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
