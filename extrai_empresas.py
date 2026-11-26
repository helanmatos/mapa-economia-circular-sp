#!/usr/bin/env python3
"""Filtra o arquivo EMPRESAS da RFB, lendo de stdin e escrevendo em stdout.

POR QUE ESTE ARQUIVO ENTROU NO PROJETO
--------------------------------------
Até 21/11/2026 o pipeline usava só o arquivo ESTABELECIMENTOS, que tem endereço
e CNAE mas não diz NADA sobre quem é a organização. Com isso, metade do item 5
do escopo do cliente ficava sem resposta:

  "Tipo (pública, privada, ONG, academia)"  -> natureza jurídica, que está aqui
  "Escala (piloto, regional, estadual)"     -> porte e capital social, aqui
  "Organização responsável"                 -> razão social, aqui

O terceiro é o mais imediato: o popup do mapa promete o nome do estabelecimento,
mas 79% deles não têm nome fantasia preenchido na Receita. A razão social está
sempre preenchida.

LAYOUT (Dados Abertos do CNPJ, arquivo Empresas, 7 colunas, ';' e latin-1)
  0 cnpj_basico        3 qualificacao_responsavel   6 ente_federativo
  1 razao_social       4 capital_social
  2 natureza_juridica  5 porte_empresa

O capital social vem com vírgula decimal ("1000,00"): normalizado para ponto na
saída, senão o leitor seguinte o toma por separador de campo.

Como nos estabelecimentos, o parser é quote-aware de propósito — razão social é
texto livre e contém ';' em alguns registros. Ver filtra_estabelecimentos.py.

USO
  unzip -p Empresas0.zip | tr -d '\\000' | iconv -f ISO-8859-1 -t UTF-8 \\
    | python extrai_empresas.py chaves.txt > empresas_0.csv

onde chaves.txt tem um cnpj_basico por linha (os que interessam). Sem o arquivo
de chaves o filtro não roda: varrer 60 milhões de empresas para guardar tudo
encheria o disco sem necessidade.
"""
import csv
import sys

I_CNPJ_BASICO, I_RAZAO, I_NATUREZA, I_CAPITAL, I_PORTE = 0, 1, 2, 4, 5
COLUNAS = 7


def carrega_chaves(caminho):
    with open(caminho, encoding='utf-8') as f:
        return {linha.strip() for linha in f if linha.strip()}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    chaves = carrega_chaves(sys.argv[1])
    print(f'    filtrando por {len(chaves)} cnpj_basico', file=sys.stderr)

    csv.field_size_limit(10 ** 7)
    leitor = csv.reader(sys.stdin, delimiter=';', quotechar='"')
    escritor = csv.writer(sys.stdout, delimiter=';', quotechar='"',
                          quoting=csv.QUOTE_ALL, lineterminator='\n')
    lidas = passaram = curtas = 0
    for campos in leitor:
        lidas += 1
        if len(campos) < COLUNAS:
            curtas += 1
            continue
        if campos[I_CNPJ_BASICO] not in chaves:
            continue
        escritor.writerow([
            campos[I_CNPJ_BASICO],
            campos[I_RAZAO],
            campos[I_NATUREZA],
            campos[I_CAPITAL].replace(',', '.'),
            campos[I_PORTE],
        ])
        passaram += 1
    print(f'    lidas={lidas} passaram={passaram} linhas_curtas={curtas}',
          file=sys.stderr)


if __name__ == '__main__':
    main()
