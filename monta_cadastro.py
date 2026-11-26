#!/usr/bin/env python3
"""Consolida o cadastro de EMPRESAS filtrado e deriva tipo, porte e academia.

    python monta_cadastro.py 20260914

Junta as partes de saida_empresas_<data>/ num só CSV e acrescenta as colunas
derivadas que respondem ao item 5 do escopo do cliente:

  razao_social ....... o nome que existe sempre (79% dos estabelecimentos não
                       têm nome fantasia preenchido)
  tipo_organizacao ... Pública / Privada / Cooperativa / Terceiro setor
  e_academia ......... heurística por razão social, em coluna própria
  porte .............. Microempresa / Pequeno porte / Demais
  faixa_capital ...... legibilidade; o valor cheio fica em capital_social

Saída: cadastro_empresas_<data>.csv, uma linha por cnpj_basico (EMPRESA), que
é depois casado com os estabelecimentos no enriquecimento.
"""
import csv
import collections
import glob
import os
import sys

from tipo_organizacao import (e_academia, faixa_capital, porte_label,
                              razao_social_publica, tipo_organizacao)

COLS_ENTRADA = ['cnpj_basico', 'razao_social', 'natureza_juridica',
                'capital_social', 'porte_empresa']


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = sys.argv[1]
    pasta = f'saida_empresas_{data}'
    arquivos = sorted(f for f in glob.glob(f'{pasta}/empresas_*.csv')
                      if os.path.getsize(f) > 0)
    if not arquivos:
        sys.exit(f'ERRO: nenhum empresas_*.csv em {pasta}/')

    vistos = {}
    duplicados = 0
    for arq in arquivos:
        with open(arq, encoding='utf-8') as f:
            for campos in csv.reader(f, delimiter=';', quotechar='"'):
                if len(campos) < len(COLS_ENTRADA):
                    continue
                r = dict(zip(COLS_ENTRADA, campos))
                if r['cnpj_basico'] in vistos:
                    duplicados += 1
                    continue
                vistos[r['cnpj_basico']] = r

    chaves_arq = os.path.join(pasta, 'chaves_cnpj_basico.txt')
    chaves = {l.strip() for l in open(chaves_arq, encoding='utf-8') if l.strip()}
    faltando = chaves - set(vistos)

    saida = f'cadastro_empresas_{data}.csv'
    campos = COLS_ENTRADA + ['tipo_organizacao', 'e_academia', 'porte', 'faixa_capital']
    with open(saida, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for cnpj in sorted(vistos):
            r = dict(vistos[cnpj])
            # o CPF embutido na razão social de MEI sai AQUI, antes de ser gravado:
            # este CSV é insumo do mapa público e do CSV rastreado no repositório.
            # Ver razao_social_publica() em tipo_organizacao.py.
            r['razao_social'] = razao_social_publica(r['razao_social'])
            r['tipo_organizacao'] = tipo_organizacao(r['natureza_juridica'])
            r['e_academia'] = 'sim' if e_academia(r['razao_social']) else ''
            r['porte'] = porte_label(r['porte_empresa'])
            r['faixa_capital'] = faixa_capital(r['capital_social'])
            w.writerow(r)

    print(f'  {len(vistos):,} empresas -> {saida}'.replace(',', '.'))
    if duplicados:
        print(f'  {duplicados} linhas duplicadas descartadas (mesmo cnpj_basico)')
    if faltando:
        pct = 100 * len(faltando) / len(chaves)
        print(f'  ATENÇÃO: {len(faltando):,} das {len(chaves):,} chaves '
              f'({pct:.2f}%) não foram achadas no cadastro'.replace(',', '.'))
    else:
        print(f'  conferência: todas as {len(chaves):,} chaves casaram'
              .replace(',', '.'))

    # ------------------------------------------------------------- panorama
    linhas = list(csv.DictReader(open(saida, encoding='utf-8')))
    for rotulo, campo in (('TIPO DE ORGANIZAÇÃO', 'tipo_organizacao'),
                          ('PORTE', 'porte'),
                          ('FAIXA DE CAPITAL', 'faixa_capital')):
        c = collections.Counter(r[campo] for r in linhas)
        print(f'\n  {rotulo}')
        for k, v in c.most_common():
            print(f'    {k:<28}{v:>8,}  {100*v/len(linhas):5.1f}%'.replace(',', '.'))

    import re as _re
    vazou = [r for r in linhas if _re.search(r'(?<!\d)\d{11}(?!\d)', r['razao_social'])]
    if vazou:
        raise SystemExit(f'ABORTADO: {len(vazou)} razões sociais ainda com CPF — '
                         f'ex.: {vazou[0]["razao_social"]!r}')
    print('\n  conferência de privacidade: nenhum CPF na razão social gravada')

    acad = [r for r in linhas if r['e_academia']]
    print(f'\n  ACADEMIA (heurística por razão social): {len(acad)}')
    for r in acad[:10]:
        print(f'    {r["razao_social"][:62]}')

    sem_fantasia_antes = 79  # medido na base de resíduos antes desta junção
    print(f'\n  razão social preenchida em {sum(1 for r in linhas if r["razao_social"].strip()):,}'
          f' de {len(linhas):,} ({100*sum(1 for r in linhas if r["razao_social"].strip())/len(linhas):.1f}%)'
          .replace(',', '.'))
    print(f'  — contra {100-sem_fantasia_antes}% de nome fantasia na base de resíduos')
    return 0


if __name__ == '__main__':
    sys.exit(main())
