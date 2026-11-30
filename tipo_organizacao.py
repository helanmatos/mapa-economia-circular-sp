#!/usr/bin/env python3
"""Deriva o TIPO e a ESCALA da organização a partir do cadastro da Receita.

Responde dois itens da matriz de classificação do escopo (item 5) que até
21/11/2026 estavam em branco:

  "Tipo (pública, privada, ONG, academia)"  -> natureza jurídica
  "Escala (piloto, regional, estadual)"     -> porte + capital social

TIPO — o que a natureza jurídica resolve e o que ela não resolve
----------------------------------------------------------------
A natureza jurídica separa com segurança PÚBLICA (1xxx), PRIVADA (2xxx) e
TERCEIRO SETOR (3xxx), e ainda isola COOPERATIVA (2143 e 2330), que é uma
categoria própria importante aqui: é a forma jurídica da maioria das
organizações de catadores, e o escopo cita "cooperativas de catadores" como
fonte e como objeto.

ACADEMIA, porém, NÃO tem natureza própria. Uma universidade pode ser autarquia
estadual (1112, caso da USP), fundação pública (1147, caso da Unesp e da
Unicamp), fundação privada (3069) ou associação privada (3999) — exatamente os
mesmos códigos de qualquer outro órgão ou ONG. Quem quiser "academia" precisa
olhar a razão social, e é o que `e_academia()` faz, por correspondência de
termos. É HEURÍSTICA, não classificação oficial: acerta instituição com nome
autoexplicativo e erra as de nome de fantasia. O rótulo devolvido é um campo
separado justamente para que ninguém o confunda com a natureza jurídica.

ESCALA — o que porte e capital dizem, e o que não dizem
-------------------------------------------------------
O escopo pede "piloto / regional / estadual". Isso é alcance geográfico de uma
iniciativa, e o cadastro não tem esse dado: o que existe é tamanho da empresa.
Então a função devolve PORTE (micro / pequeno / demais), que é dado oficial, e
não inventa um alcance que a fonte não sustenta. A correspondência entre os dois
é parcial e está dita assim nos documentos — micro empresa não é sinônimo de
piloto. "Ideia" e "piloto" só sairiam de pesquisa primária, como o documento
técnico já registra.

O porte vem do cadastro com uma ressalva conhecida: o código 00 ("não
informado") é frequente e NÃO quer dizer empresa grande. Ele vira 'Não
informado', nunca é tratado como 'Demais'.
"""
import re
import unicodedata

# ------------------------------------------------------------------- TIPO
COOPERATIVAS = {'2143', '2330'}

# Dentro de 2xxx, estas duas são estatais na prática, apesar de empresariais.
EMPRESA_ESTATAL = {'2011', '2038'}


def tipo_organizacao(natureza):
    """Classe da organização a partir do código de natureza jurídica (4 dígitos)."""
    cod = (natureza or '').strip().zfill(4)
    if not cod or cod in ('0000', '8885'):
        return 'Não informado'
    if cod in COOPERATIVAS:
        return 'Cooperativa'
    if cod in EMPRESA_ESTATAL:
        return 'Pública'
    inicial = cod[0]
    return {
        '1': 'Pública',
        '2': 'Privada',
        '3': 'Terceiro setor',
        '4': 'Pessoa física',
        '5': 'Internacional',
    }.get(inicial, 'Não informado')


# --------------------------------------------------------------- ACADEMIA
# Termos que, na razão social, identificam instituição de ensino ou pesquisa.
# Sem acento porque a comparação normaliza antes.
#
# CASAM POR PALAVRA INTEIRA, não por substring. A primeira versão usava
# substring e a sigla ETEC pegou ACETEC, ZETEC, ADETEC, DETEC, NUNETEC, AUGETEC
# e RETEC — oito falsos positivos nos dez primeiros resultados, todas empresas
# de manutenção com nome terminado em -TEC. Siglas curtas exigem \b dos dois
# lados; expressões longas não têm o problema, mas usam a mesma regra.
#
# 'INSTITUTO' sozinho fica de fora de propósito: pega instituto de beleza, de
# massagem, de estética. Só entra combinado.
# Duas podas feitas contra falso positivo REAL encontrado na base:
#   ETEC / FATEC .... existe "ETEC COMERCIO DE SUCATAS LTDA", empresa de sucata
#                     chamada ETEC; pelo nome não dá para distinguir da escola.
#   PAULA SOUZA ..... MEI usa o nome da pessoa como razão social, então o termo
#                     solto pegava "EMERSON DE PAULA SOUZA". Trocado por
#                     EDUCACAO TECNOLOGICA, que é como o Centro Paula Souza
#                     aparece de fato ("CENTRO ESTADUAL DE EDUCACAO
#                     TECNOLOGICA PAULA SOUZA") e não casa com nome de pessoa.
# Depois das podas sobra essencialmente NADA, e isso é o achado: universidade
# não se cadastra com CNAE de resíduo nem de reparo. Mapear academia exige outra
# fonte (o Diretório de Grupos de Pesquisa do CNPq, por exemplo), não esta.
TERMOS_ACADEMIA = (
    'UNIVERSIDADE', 'UNIVERSIDADES', 'FACULDADE', 'FACULDADES',
    'INSTITUTO FEDERAL', 'CENTRO UNIVERSITARIO', 'ESCOLA TECNICA',
    'EDUCACAO TECNOLOGICA', 'INSTITUTO DE PESQUISA', 'CENTRO DE PESQUISA',
    'FUNDACAO DE AMPARO', 'FUNDACAO DE APOIO',
    'SENAI', 'SENAC', 'SESI', 'SESC', 'EMBRAPA',
)
_RE_ACADEMIA = re.compile(
    r'\b(?:' + '|'.join(re.escape(t) for t in TERMOS_ACADEMIA) + r')\b')


def _normaliza(texto):
    t = unicodedata.normalize('NFKD', str(texto or ''))
    t = t.encode('ascii', 'ignore').decode('ascii').upper()
    return re.sub(r'\s+', ' ', t).strip()


def e_academia(razao_social):
    """HEURÍSTICA por razão social. Ver a ressalva no cabeçalho do módulo."""
    return bool(_RE_ACADEMIA.search(_normaliza(razao_social)))


# -------------------------------------------------- RAZÃO SOCIAL PUBLICÁVEL
# O MEI não tem nome empresarial: a Receita monta a razão social juntando o nome
# da pessoa ao seu CPF ("ANTONIO GILMAR MANTOVANI 78033179872") ou prefixando o
# CNPJ básico ("65.752.017 ARMELINDO FERREIRA DO NASCIMENTO"). Na edição de
# 2026-09-14 isso é 17.285 de 83.338 empresas (20,7%) com CPF embutido.
#
# CUIDADO COM O DENOMINADOR: 83.338 é a EXTRAÇÃO INTEIRA da Receita, o universo
# sobre o qual esta limpeza roda — aqui, na origem, antes de qualquer recorte de
# CNAE. NÃO é o tamanho da base publicada no mapa, que é bem menor porque o
# recorte vigente (cnaes_circulares.TODOS) deixou CNAEs de fora, entre eles a
# divisão 95 inteira em 29/11/2026. Quem apura a base publicada é
# `cadastro_numeros.N_EMPRESAS`, e é de lá que o número sai para os documentos;
# de propósito não repito a cifra dele aqui, para este comentário não envelhecer
# junto com o recorte. Reaproveitar 83.338 como tamanho da base foi exatamente o
# erro que os quatro documentos e o README cometeram até 30/11/2026.
#
# O par 17.285/83.338 fica literal porque o arquivo bruto de EMPRESAS da Receita
# não é versionado no repositório: não há como recontar a partir do que sobrou. O
# mesmo registro vive em cadastro_numeros.CPF_REMOVIDOS e N_EXTRACAO_BRUTA, e o
# texto que vai aos documentos é CAD.paragrafo_cpf(), que já diz explicitamente
# que os dois números falam da extração, não da base.
#
# O mapa é público e o CSV enriquecido é arquivo rastreado no repositório, então
# o CPF sairia nas duas pontas. Mascarar só no popup não resolveria: bastaria
# baixar o CSV. Por isso a limpeza é feita AQUI, na origem, e o CPF não chega a
# existir em nenhum arquivo derivado.
#
# Nada de valor analítico se perde: o estabelecimento continua identificado pelo
# CNPJ, que é dado público de pessoa jurídica e já está na base. O CPF só
# identificaria a pessoa física por trás do MEI, que não é o objeto do mapa.
_RE_CPF_NU = re.compile(r'(?<!\d)\d{11}(?!\d)')              # 78033179872
_RE_CPF_PONT = re.compile(r'(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)')  # 780.331.798-72
_RE_CNPJ_PREFIXO = re.compile(r'^\d{2}\.\d{3}\.\d{3}\s+')    # "65.752.017 NOME"


def razao_social_publica(razao):
    """Razão social sem CPF, pronta para ir ao mapa e ao CSV publicado.

    Também remove o CNPJ básico prefixado, que não é sensível (é identificador de
    pessoa jurídica) mas duplica um campo que a base já tem e só suja o popup.
    """
    t = str(razao or '').strip()
    t = _RE_CNPJ_PREFIXO.sub('', t)
    t = _RE_CPF_PONT.sub('', t)
    t = _RE_CPF_NU.sub('', t)
    return re.sub(r'\s+', ' ', t).strip(' -,')


# ------------------------------------------------------------------ PORTE
PORTE = {
    '01': 'Microempresa',
    '03': 'Empresa de pequeno porte',
    '05': 'Demais',
}


def porte_label(codigo):
    cod = (codigo or '').strip().zfill(2)
    return PORTE.get(cod, 'Não informado')


# --------------------------------------------------------- CAPITAL SOCIAL
# Faixas usadas só para dar legibilidade ao mapa; o valor cheio continua no CSV.
def faixa_capital(valor):
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return 'Não informado'
    if v <= 0:
        return 'Não informado'
    if v < 50_000:
        return 'até R$ 50 mil'
    if v < 500_000:
        return 'R$ 50 mil a 500 mil'
    if v < 5_000_000:
        return 'R$ 500 mil a 5 milhões'
    return 'acima de R$ 5 milhões'


if __name__ == '__main__':
    casos = [
        ('1112', 'UNIVERSIDADE DE SAO PAULO'),
        ('1147', 'UNIVERSIDADE ESTADUAL DE CAMPINAS'),
        ('2143', 'COOPERATIVA DE CATADORES DE MATERIAIS RECICLAVEIS'),
        ('2062', 'RECICLAGEM BRASIL LTDA'),
        ('3999', 'ASSOCIACAO DE CATADORES DE SAO PAULO'),
        ('3069', 'FUNDACAO DE AMPARO A PESQUISA'),
        ('2011', 'EMPRESA PUBLICA DE LIMPEZA URBANA'),
        ('1031', 'PREFEITURA MUNICIPAL DE SANTOS'),
        ('0000', 'SEM NATUREZA'),
        # falsos positivos reais que a versão por substring aceitava
        ('2062', 'ACETEC - NAO TECIDOS, COMERCIO E SERVICOS LTDA'),
        ('2062', 'ZETEC ABC ELETRONICA LTDA'),
        ('2062', 'ETEC COMERCIO DE SUCATAS LTDA'),
        ('2062', 'RETEC PRESTACAO DE SERVICOS LTDA'),
        # verdadeiros positivos, que precisam continuar casando
        ('1112', 'CENTRO ESTADUAL DE EDUCACAO TECNOLOGICA PAULA SOUZA'),
        ('2135', '59.929.242 EMERSON DE PAULA SOUZA'),
        ('3077', 'SENAC SAO PAULO'),
    ]
    print('--- razão social publicável (remoção de CPF) ---')
    for bruta in ('ANTONIO GILMAR MANTOVANI 78033179872',
                  '65.752.017 ARMELINDO FERREIRA DO NASCIMENTO',
                  'JOSE DA SILVA 780.331.798-72',
                  'RC CACAMBAS LTDA',
                  'COOPERATIVA 12345678901 DE CATADORES'):
        print(f'  {bruta:<46}-> {razao_social_publica(bruta)}')
    print()
    print(f"{'natureza':<9}{'tipo':<16}{'academia':<10}razão social")
    for nat, razao in casos:
        print(f'{nat:<9}{tipo_organizacao(nat):<16}'
              f'{("sim" if e_academia(razao) else "-"):<10}{razao}')
    print()
    for c in ('01', '03', '05', '00', ''):
        print(f'  porte {c!r:<6}-> {porte_label(c)}')
    for v in ('0', '12000', '250000', '3000000', '80000000', ''):
        print(f'  capital {v!r:<12}-> {faixa_capital(v)}')
