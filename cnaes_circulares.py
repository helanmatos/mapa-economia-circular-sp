#!/usr/bin/env python3
"""Lista única de CNAEs do mapa, com a categoria circular de cada um.

POR QUE ESTE ARQUIVO EXISTE
---------------------------
Até 20/11/2026 o mapa usava 10 CNAEs (Grupo 38 + 3900-5/00) e, com base nisso,
os três documentos afirmavam que **Reuso, Remanufatura e Logística reversa têm
zero iniciativas porque não possuem CNAE próprio na Receita Federal**.

Isso está errado. A afirmação foi verificada contra a tabela oficial de CNAEs
(Cnaes.zip dos Dados Abertos do CNPJ, edição 2026-09-14) em 21/11/2026 e as três
categorias TÊM código próprio. O que havia era um recorte estreito: a lista de 10
cobre só a cadeia de resíduo sólido, que é uma das seis categorias da ISO 59000.

Setores que a PNRS (Lei 12.305/2010) nomeia explicitamente — e que o escopo do
cliente lista — estavam de fora e entraram em 21/11/2026:
  - pneus ................. 2212-9/00 (reforma de pneumáticos usados)
  - baterias .............. 2722-8/02, 3313-9/02
  - eletroeletrônicos ..... 9511-8/00, 9512-6/00, 9521-5/00 — e TODOS JÁ SAÍRAM:
                            o 9511-8/00 em 21/11 (CNAE dominado por TI, ver
                            EXCLUIDOS) e os outros dois em 29/11, com a divisão
                            95 (ver REPARO_FORA)

ONDE FOI TRAÇADA A LINHA (e por quê)
------------------------------------
FORA - divisão 95 (reparação de objetos pessoais e domésticos), desde 29/11/2026:
reparar é estratégia circular de primeira ordem no esquema dos 9R (R3 reuse /
R4 repair), mas o escopo do cliente pede "reuso" e nunca menciona reparo. É
exclusão de ESCOPO, não de dado. Ver REPARO_FORA, que traz a medição e o caminho
de volta.

FORA - divisão 33 (manutenção e reparação industrial), com UMA exceção: é
manutenção de bem de capital, rotina de operação industrial, não iniciativa
circular. Entra só o 3313-9/02 (baterias e acumuladores), por ser setor nomeado
na PNRS. A linha é discutível e foi registrada aqui de propósito: se o cliente
quiser a divisão 33 inteira, é uma linha a mudar, não uma reextração nova.

FORA - 4511-1/02 e afins (veículos usados): revenda de automóvel é comércio
corrente, e entraria com dezenas de milhares de registros que afogariam o mapa
sem dizer nada sobre circularidade. Peças usadas (4530-7/04, 4541-2/07) ficam,
porque aí o objeto da transação é o componente recuperado.

FORA - fabricação (2211-1/00 pneus novos, 2721-0/00 pilhas, 2740-6/01 lâmpadas):
produzir o item não é tratá-lo no fim da vida.
"""

# ---------------------------------------------------------------- base original
# Os 10 CNAEs da cadeia de resíduo sólido urbano, que já estavam no mapa.
RESIDUOS = {
    '3811400': 'Coleta de resíduos não-perigosos',
    '3812200': 'Coleta de resíduos perigosos',
    '3821100': 'Tratamento e disposição de resíduos não-perigosos',
    '3822000': 'Tratamento e disposição de resíduos perigosos',
    '3831901': 'Recuperação de sucatas de alumínio',
    '3831999': 'Recuperação de materiais metálicos, exceto alumínio',
    '3832700': 'Recuperação de materiais plásticos',
    '3839401': 'Usinas de compostagem',
    '3839499': 'Recuperação de materiais não especificados anteriormente',
    '3900500': 'Descontaminação e outros serviços de gestão de resíduos',
}

# -------------------------------------------------------------- ampliação 21/11
# Remanufatura: devolver o produto usado a uma condição de uso equivalente à de
# novo. É a definição da ISO 59000 e é literalmente o que estes CNAEs descrevem.
REMANUFATURA = {
    '2212900': 'Reforma de pneumáticos usados',
    '2722802': 'Recondicionamento de baterias e acumuladores para veículos',
    '2950600': 'Recondicionamento e recuperação de motores para veículos',
    '3313902': 'Manutenção e reparação de baterias e acumuladores elétricos',
}

# Reuso: recolocar o produto em circulação (revenda de usado). É a estratégia
# "Reuso" que o escopo lista entre as seis categorias.
#
# A outra ponta — reparo, a divisão 95 — SAIU em 29/11/2026; ver REPARO_FORA.
REUSO = {
    '4785799': 'Comércio varejista de outros artigos usados',
    '4530704': 'Comércio a varejo de peças e acessórios usados para veículos',
    '4541207': 'Comércio a varejo de peças e acessórios usados para motos',
}

# Reparo (divisão 95): FORA do mapa desde 29/11/2026, por decisão de escopo.
#
# POR QUE SAIU
# ------------
# Tecnicamente a inclusão se sustentava: prolongar a vida de um produto em uso é
# R3/R4 no esquema dos 9R. Mas o escopo do cliente foi medido palavra por palavra
# e o veredito é inequívoco:
#     "reuso" .............................. 5 menções (é categoria pedida,
#                                            e o item 11 pede "% por tipo")
#     reparo / reparação / conserto /
#     manutenção / oficina / usado ......... 0 menções
# Ou seja: a Maiara pediu reuso, nunca pediu reparação. Eram 44.436
# estabelecimentos, 75,8% da camada — três quartos de uma camada feita para
# povoar uma categoria do escopo não eram daquela categoria.
#
# O QUE O CORTE CUSTA (registrado de propósito)
# ---------------------------------------------
# 29.554 dos 44.436 (dois terços do corte) eram o setor Eletroeletrônicos da
# PNRS — 9512-6/00 (16.180) e 9521-5/00 (13.374). Com a saída, nenhum CNAE do
# mapa carrega mais esse rótulo de setor, e SETOR_PNRS perdeu as duas entradas.
# A CATEGORIA "Logística reversa" não foi afetada: ela tem CNAEs próprios de
# atacado de sucata.
#
# COMO REVERTER
# -------------
# Mover as linhas desejadas de volta para REUSO e recriar o grupo correspondente
# em dados_app.REUSO_GRUPOS — a trava `_na_ui_reuso != set(_REUSO)` obriga a
# fazer as duas coisas, então não há como voltar pela metade sem erro. Os ícones
# seguem definidos em icones.py justamente para isso. Não é preciso reextrair: o
# CSV da ampliação continua com estas linhas, e o filtro é na carga.
REPARO_FORA = {
    '9512600': 'Reparação e manutenção de equipamentos de comunicação',
    '9521500': 'Reparação de eletroeletrônicos de uso pessoal e doméstico',
    '9529101': 'Reparação de calçados, bolsas e artigos de viagem',
    '9529103': 'Reparação de relógios',
    '9529105': 'Reparação de artigos do mobiliário',
    '9529106': 'Reparação de jóias',
    '9529199': 'Reparação de outros objetos pessoais e domésticos',
}

# Logística reversa: a camada de intermediação que faz o material voltar à
# cadeia produtiva. É o elo que o escopo pede e que a lista de 10 não tinha.
LOGISTICA_REVERSA = {
    '4687701': 'Comércio atacadista de resíduos de papel e papelão',
    '4687702': 'Comércio atacadista de resíduos e sucatas não-metálicos',
    '4687703': 'Comércio atacadista de resíduos e sucatas metálicos',
}

# ------------------------------------------------------------------ EXCLUÍDO
# Fica FORA do mapa, embora a extração de 21/11/2026 o tenha trazido.
#
# 9511-8/00 "Reparação e manutenção de computadores e periféricos" rendeu 55.913
# estabelecimentos em SP — sozinho, 40% de tudo que os 29 CNAEs trouxeram. Fui
# ver quem são. Dos 7.398 com nome fantasia preenchido:
#     2,8% têm no nome algo de conserto/reparo/assistência/manutenção
#    34,6% têm consultoria, sistemas, software, soluções, tecnologia ou digital
# A amostra é "DATA2TI INFORMATICA E CONSULTORIA", "GENESIS CONSULTORIA EM
# TECNOLOGIA DIGITAL", "ADS SISTEMAS" — prestador de serviço de TI que usa este
# CNAE por conveniência, não oficina que conserta equipamento.
#
# Os vizinhos NÃO têm esse problema e por isso ficaram:
#    9512-6/00 (comunicação) ......... 14,1% reparo contra  9,6% TI
#    9521-5/00 (eletroeletrônicos) ... 19,4% reparo contra  5,3% TI
#
# Incluí-lo inflaria a economia circular paulista com software house. A decisão
# é revisável: basta mover a linha de volta para REUSO e reextrair.
EXCLUIDOS = {
    '9511800': 'Reparação e manutenção de computadores e periféricos '
               '(CNAE dominado por serviços de TI — ver nota acima)',
    # Retirado em 26/11/2026 a pedido do cliente. Eram 1.728 estabelecimentos em
    # 351 municípios, e tecnicamente a inclusão se sustentava (prolongar a vida de
    # um produto em uso é R4 reparo). A exclusão é de ESCOPO, não de dado: para
    # voltar, basta mover esta linha de volta para REUSO e recriar o grupo
    # 'mobilidade' em dados_app.REUSO_GRUPOS — o ícone de bicicleta continua
    # definido em icones.py justamente para isso.
    '9529104': 'Reparação de bicicletas e outros veículos não-motorizados '
               '(fora do escopo por decisão do cliente, 26/11/2026)',
}

# ----------------------------------------------------------------- consolidação
DESCRICAO = {}
for _d in (RESIDUOS, REMANUFATURA, REUSO, LOGISTICA_REVERSA):
    DESCRICAO.update(_d)

TODOS = frozenset(DESCRICAO)

# Categoria circular da ISO 59000 por CNAE. Os de resíduo mantêm exatamente o
# mapeamento que enriquece.py já usava — não mexer aqui muda número publicado.
CATEGORIA = {}
CATEGORIA.update({c: 'Remanufatura' for c in REMANUFATURA})
CATEGORIA.update({c: 'Reuso' for c in REUSO})
CATEGORIA.update({c: 'Logística reversa' for c in LOGISTICA_REVERSA})

# Setor da PNRS, para os documentos poderem dizer o que cada setor cobre.
#
# Eletroeletrônicos saiu em 29/11/2026 junto com a divisão 95: os dois CNAEs que
# carregavam esse rótulo (9512-6/00 e 9521-5/00) eram reparação. Ver REPARO_FORA.
SETOR_PNRS = {
    '2212900': 'Pneus',
    '2722802': 'Baterias',
    '3313902': 'Baterias',
}

# Marca o que entrou na ampliação, para o app e os documentos poderem separar a
# camada nova da base histórica sem comparar listas na mão.
AMPLIACAO = frozenset(REMANUFATURA) | frozenset(REUSO) | frozenset(LOGISTICA_REVERSA)

if __name__ == '__main__':
    print(f'CNAEs no mapa: {len(TODOS)}  '
          f'(resíduos {len(RESIDUOS)} + ampliação {len(AMPLIACAO)})')
    print(f'excluídos de propósito: {len(EXCLUIDOS) + len(REPARO_FORA)}  '
          f'({len(EXCLUIDOS)} por qualidade de dado + {len(REPARO_FORA)} por escopo)')
    for rotulo, grupo in (('RESÍDUOS', RESIDUOS), ('REMANUFATURA', REMANUFATURA),
                          ('REUSO', REUSO), ('LOGÍSTICA REVERSA', LOGISTICA_REVERSA),
                          ('EXCLUÍDOS', EXCLUIDOS),
                          ('REPARO — FORA POR ESCOPO (29/11/2026)', REPARO_FORA)):
        print(f'\n{rotulo} ({len(grupo)})')
        for c, d in sorted(grupo.items()):
            pnrs = f'  [PNRS: {SETOR_PNRS[c]}]' if c in SETOR_PNRS else ''
            print(f'  {c}  {d}{pnrs}')
