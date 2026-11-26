#!/usr/bin/env python3
"""
Enriquecimento das bases de iniciativas de economia circular (SP):
  - Região Administrativa (RA) por município (item 2/8 do escopo formal)
  - Categoria circular ISO 59000 (item 4 do escopo formal)

Gera:
  - empresas_sp_circular_enriquecido.csv  (residuos + RA + categoria_circular)
  - energia_biomassa_biogas_enriquecido.csv (energia + RA + categoria_circular)
  - kpis_regiao_administrativa.csv (contagem de iniciativas por RA - item 11)
  - kpis_categoria_circular.csv (contagem por categoria circular - item 11)
"""
import csv
import os
import unicodedata


def normaliza(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode('ascii')
    return s.upper().strip()


# Correcoes manuais para nomes que nao normalizam identico entre as fontes.
# TUDO e canonizado para a grafia da MALHA DO IBGE, que e a fonte oficial e a
# que desenha os poligonos do mapa. Por isso 'LUIZ ANTONIO' (grafia da tabela
# municipio->RA) vira 'LUIS ANTONIO' (grafia do IBGE), e nao o contrario.
#   - o hifen nao e removido pela normalizacao;
#   - "Luis"/"Luiz" e "Ipaucu"/"Ipaussu" sao grafias alternativas entre fontes;
#   - o acento agudo suspenso (´) que a ANEEL usa no lugar do apostrofo reto (')
#     normaliza para ESPACO, nao para nada: "d´Oeste" -> "D OESTE";
#   - uma linha da ANEEL traz "municipio, estado" no campo de municipio.
ALIASES = {
    'BIRITIBA-MIRIM': 'BIRITIBA MIRIM',
    'LUIZ ANTONIO': 'LUIS ANTONIO',
    "SAO JOAO DO PAU-D'ALHO": "SAO JOAO DO PAU D'ALHO",
    'IPAUCU': 'IPAUSSU',
    'SANTA BARBARA D OESTE': "SANTA BARBARA D'OESTE",
    'GUARULHOS, SAO PAULO': 'GUARULHOS',
    # grafias do Inventario da CETESB (extrai_cetesb.py)
    'MOGI-MIRIM': 'MOGI MIRIM',
    'SAO LUIS DO PARAITINGA': 'SAO LUIZ DO PARAITINGA',
}


def chave(municipio):
    """Chave canonica de municipio para casar as tres fontes (empresas, energia,
    malha do IBGE, tabela de RA).

    Use SEMPRE esta funcao ao comparar nomes vindos de fontes diferentes. Normalizar
    so um dos lados faz o join falhar em silencio: foi assim que 105 das 239 usinas
    de energia (44%) ficaram fora do indice de maturidade — a agregacao usava
    upper(), que preserva acento, e a consulta usava normaliza(), que remove.
    """
    k = normaliza(municipio)
    return ALIASES.get(k, k)

# Categoria circular ISO 59000 (item 4 do escopo). CNAEs de tratamento/disposicao
# final e descontaminacao ficam fora das 6 categorias "circulares" propriamente
# ditas -> bucket honesto "Tratamento/disposição" (gestao linear, nao circular).
CATEGORIA_CNAE = {
    '3811400': 'Reciclagem',            # coleta de residuos nao-perigosos (alimenta reciclagem)
    '3812200': 'Tratamento/disposição',  # coleta de residuos perigosos
    '3821100': 'Tratamento/disposição',  # tratamento/disposicao nao-perigosos
    '3822000': 'Tratamento/disposição',  # tratamento/disposicao perigosos
    '3831901': 'Reciclagem',            # recuperacao sucata aluminio
    '3831999': 'Reciclagem',            # recuperacao sucata metalica
    '3832700': 'Reciclagem',            # recuperacao plasticos
    '3839401': 'Bioeconomia',           # usinas de compostagem
    '3839499': 'Reciclagem',            # recuperacao de materiais (outros)
    '3900500': 'Tratamento/disposição',  # descontaminacao
}

# Ampliacao de 21/11/2026: Reuso, Remanufatura e Logistica reversa. Os 10 CNAEs
# de residuo acima NAO mudam — mexer neles mudaria numero ja publicado. Os novos
# vem de cnaes_circulares.py, que e tambem o que o filtro de extracao le, para
# nao haver duas listas discordando. Ver la o porque de cada inclusao.
from cnaes_circulares import CATEGORIA as _CATEGORIA_AMPLIACAO

for _cnae, _cat in _CATEGORIA_AMPLIACAO.items():
    if _cnae in CATEGORIA_CNAE:
        raise SystemExit(f'CNAE {_cnae} em duas listas — resolva antes de rodar')
    CATEGORIA_CNAE[_cnae] = _cat
CATEGORIA_ENERGIA = {
    'biomassa': 'Valorização energética',
    'biogas': 'Valorização energética',
}



# ------------------------------------------------- cadastro da EMPRESA (item 5)
# A base de estabelecimentos tem nome_fantasia, que está vazio em 79% dos casos:
# o popup do mapa abria sem identificar a iniciativa. A razão social está no
# arquivo EMPRESAS da Receita, que é indexado por cnpj_basico (os 8 primeiros
# dígitos) — vários estabelecimentos da mesma empresa compartilham a chave.
#
# Junto com ela vêm natureza jurídica (-> tipo de organização) e porte/capital
# (-> escala), que respondem o item 5 da matriz de classificação do escopo. Ver
# tipo_organizacao.py para o que cada derivação sustenta e o que não sustenta.
DATA_CADASTRO = '20260914'
CAMPOS_CADASTRO = ['razao_social', 'tipo_organizacao', 'e_academia', 'porte',
                   'faixa_capital']


def carrega_cadastro(data=DATA_CADASTRO):
    arq = f'cadastro_empresas_{data}.csv'
    if not os.path.exists(arq):
        print(f'  AVISO: {arq} não encontrado — razão social, tipo e porte '
              f'ficarão em branco. Rode monta_cadastro.py {data}.')
        return {}
    cad = {r['cnpj_basico']: r for r in csv.DictReader(open(arq, encoding='utf-8'))}
    print(f'  cadastro: {len(cad):,} empresas carregadas'.replace(',', '.'))
    return cad


def aplica_cadastro(row, cad):
    """Preenche as colunas da empresa na linha do estabelecimento.

    Devolve True se a chave casou. Chave que não casa deixa os campos vazios em
    vez de abortar: o mapa ainda funciona sem a razão social, e o relatório
    final diz quantas faltaram.
    """
    c = cad.get(row.get('cnpj_basico', ''))
    for campo in CAMPOS_CADASTRO:
        row[campo] = (c or {}).get(campo, '')
    return c is not None


def carrega_ra():
    ra = {}
    with open('municipios_regiao_administrativa.csv', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            # passa pela mesma chave canonica: a tabela de RA grafa 2 municipios
            # diferente da malha do IBGE (Luiz/Luis Antonio, Pau-d'Alho/Pau d'Alho)
            ra[chave(row['municipio_norm'])] = row['regiao_administrativa']
    return ra


def busca_ra(municipio, ra_map):
    return ra_map.get(chave(municipio), '')


def enriquece_residuos(ra_map, cad):
    entrada = 'empresas_sp_circular_geo.csv'
    saida = 'empresas_sp_circular_enriquecido.csv'
    sem_ra = sem_cad = 0
    with open(entrada, encoding='utf-8') as fin, open(saida, 'w', newline='', encoding='utf-8') as fout:
        reader = csv.DictReader(fin)
        campos = reader.fieldnames + ['regiao_administrativa', 'categoria_circular'] + CAMPOS_CADASTRO
        writer = csv.DictWriter(fout, fieldnames=campos)
        writer.writeheader()
        n = 0
        for row in reader:
            ra = busca_ra(row['municipio'], ra_map)
            if not ra:
                sem_ra += 1
            row['regiao_administrativa'] = ra
            row['categoria_circular'] = CATEGORIA_CNAE.get(row['cnae_principal'], '')
            if not aplica_cadastro(row, cad):
                sem_cad += 1
            writer.writerow(row)
            n += 1
    print(f"residuos: {n} linhas ({sem_ra} sem RA, {sem_cad} sem cadastro) -> {saida}")


def enriquece_energia(ra_map):
    entrada = 'energia_biomassa_biogas_sp.csv'
    saida = 'energia_biomassa_biogas_enriquecido.csv'
    sem_ra = 0
    with open(entrada, encoding='utf-8') as fin, open(saida, 'w', newline='', encoding='utf-8') as fout:
        reader = csv.DictReader(fin)
        campos = reader.fieldnames + ['regiao_administrativa', 'categoria_circular']
        writer = csv.DictWriter(fout, fieldnames=campos)
        writer.writeheader()
        n = 0
        for row in reader:
            ra = busca_ra(row['municipio'], ra_map)
            if not ra:
                sem_ra += 1
            cat_energia = 'biogas' if row['categoria_energia'] == 'Biogás' else 'biomassa'
            row['regiao_administrativa'] = ra
            row['categoria_circular'] = CATEGORIA_ENERGIA.get(cat_energia, '')
            writer.writerow(row)
            n += 1
    print(f"energia: {n} linhas ({sem_ra} sem RA) -> {saida}")



def enriquece_ampliacao(ra_map, cad):
    """Reuso, remanufatura e logística reversa — base separada, de propósito.

    Ver monta_ampliacao.py: esta base NÃO entra nos KPIs da base de resíduos,
    porque todo número publicado do projeto é contado de lá e o índice de
    maturidade mede especificamente a cadeia de resíduo sólido. A ampliação tem
    arquivos de KPI próprios, com sufixo _ampliacao.
    """
    entrada = 'empresas_sp_ampliacao_geo.csv'
    saida = 'empresas_sp_ampliacao_enriquecido.csv'
    if not os.path.exists(entrada):
        print(f'ampliação: {entrada} não existe ainda — pulando')
        return
    # A checagem vem ANTES de abrir a saída: a versão anterior abria o arquivo de
    # saída no mesmo `with` e só então abortava, deixando um CSV vazio no disco que
    # o dados_app.py encontrava e tentava consultar.
    with open(entrada, encoding='utf-8') as fin:
        cabecalho = csv.DictReader(fin).fieldnames or []
    if 'latitude' not in cabecalho:
        raise SystemExit(f'ABORTADO: {entrada} não tem coluna latitude. '
                         f'Rode antes: geocodifica_cep.py {entrada}')

    sem_ra = sem_cad = divergente = 0
    with open(entrada, encoding='utf-8') as fin, open(saida, 'w', newline='', encoding='utf-8') as fout:
        reader = csv.DictReader(fin)
        campos = reader.fieldnames + ['regiao_administrativa', 'categoria_circular'] + CAMPOS_CADASTRO
        writer = csv.DictWriter(fout, fieldnames=campos)
        writer.writeheader()
        n = 0
        for row in reader:
            ra = busca_ra(row['municipio'], ra_map)
            if not ra:
                sem_ra += 1
            row['regiao_administrativa'] = ra
            cat = CATEGORIA_CNAE.get(row['cnae_principal'], '')
            row['categoria_circular'] = cat
            # a coluna categoria_iso foi gravada pelo monta_ampliacao.py a partir
            # da MESMA fonte (cnaes_circulares.CATEGORIA). Se as duas divergirem,
            # as listas saíram de sincronia e é preciso saber.
            if row.get('categoria_iso') and row['categoria_iso'] != cat:
                divergente += 1
            if not aplica_cadastro(row, cad):
                sem_cad += 1
            writer.writerow(row)
            n += 1
    print(f"ampliacao: {n} linhas ({sem_ra} sem RA, {sem_cad} sem cadastro) -> {saida}")
    if divergente:
        raise SystemExit(f'ABORTADO: {divergente} linhas com categoria_iso != '
                         f'categoria_circular — listas de CNAE em desacordo')


def kpis_ampliacao():
    """KPIs da ampliação, em arquivos próprios para não contaminar os publicados."""
    import duckdb
    arq = 'empresas_sp_ampliacao_enriquecido.csv'
    if not os.path.exists(arq):
        return
    con = duckdb.connect()
    base = f"""SELECT regiao_administrativa, categoria_circular, camada
               FROM read_csv('{arq}', header=true, all_varchar=true)
               WHERE latitude IS NOT NULL AND latitude != ''"""
    con.sql(f"""COPY (SELECT regiao_administrativa, count(*) n_iniciativas
                      FROM ({base}) WHERE regiao_administrativa != ''
                      GROUP BY 1 ORDER BY 2 DESC)
                TO 'kpis_regiao_administrativa_ampliacao.csv' (HEADER)""")
    con.sql(f"""COPY (SELECT categoria_circular, count(*) n_iniciativas
                      FROM ({base}) WHERE categoria_circular != ''
                      GROUP BY 1 ORDER BY 2 DESC)
                TO 'kpis_categoria_circular_ampliacao.csv' (HEADER)""")
    print("\n=== KPI ampliação: por categoria (só pontos no mapa) ===")
    con.sql("SELECT * FROM read_csv('kpis_categoria_circular_ampliacao.csv', header=true)").show()


def kpis():
    import duckdb
    con = duckdb.connect()
    sql_uniao = """
    SELECT regiao_administrativa, categoria_circular FROM read_csv('empresas_sp_circular_enriquecido.csv', header=true, all_varchar=true)
    WHERE latitude IS NOT NULL AND latitude != ''
    UNION ALL
    SELECT regiao_administrativa, categoria_circular FROM read_csv('energia_biomassa_biogas_enriquecido.csv', header=true, all_varchar=true)
    """
    con.sql(f"""
        COPY (SELECT regiao_administrativa, count(*) n_iniciativas
              FROM ({sql_uniao}) WHERE regiao_administrativa != ''
              GROUP BY 1 ORDER BY 2 DESC)
        TO 'kpis_regiao_administrativa.csv' (HEADER)
    """)
    con.sql(f"""
        COPY (SELECT categoria_circular, count(*) n_iniciativas
              FROM ({sql_uniao}) WHERE categoria_circular != ''
              GROUP BY 1 ORDER BY 2 DESC)
        TO 'kpis_categoria_circular.csv' (HEADER)
    """)
    print("\n=== KPI: iniciativas por Região Administrativa ===")
    con.sql("SELECT * FROM read_csv('kpis_regiao_administrativa.csv', header=true)").show(max_rows=20)
    print("=== KPI: iniciativas por categoria circular ===")
    con.sql("SELECT * FROM read_csv('kpis_categoria_circular.csv', header=true)").show()


if __name__ == '__main__':
    ra_map = carrega_ra()
    cad = carrega_cadastro()
    enriquece_residuos(ra_map, cad)
    enriquece_energia(ra_map)
    kpis()
    # A ampliação vem DEPOIS dos KPIs publicados de propósito: ela é um acréscimo,
    # não um pré-requisito. Se a geocodificação dela ainda não rodou, o aborto não
    # pode deixar a base de resíduos pela metade.
    enriquece_ampliacao(ra_map, cad)
    kpis_ampliacao()
