#!/usr/bin/env python3
"""Tira do nome do logradouro o qualificador de faixa que a Receita cola nele.

O PROBLEMA (medido em 27/11/2026)
---------------------------------
O campo `logradouro` do cadastro da Receita Federal não traz só o nome da rua:
em parte dos registros ele vem com o qualificador da FAIXA DE CEP grudado no
fim, porque é assim que os Correios delimitam o trecho:

    RUA PARANA - DE 1768/1769 AO FIM
    RUA JOAO GOMES GUIMARAES - ATE 248 - LADO PAR
    AVENIDA ALBERTO SANTOS DUMONT - DE 251 A 329 - LADO IMPAR
    CHACARA RIMA - ZONA RURAL
    RUA DONA MARIETA FRANCA QUADRA          (grafia local de Bauru)

Nenhuma dessas strings é um nome de rua, e o Nominatim não acha nenhuma delas.
Na base de reuso isso derrubou 567 dos 611 logradouros afetados — 93%. O efeito
no mapa era visível e enganoso: Bauru, 7º município do estado, ficava com 224 de
seus 605 estabelecimentos amontoados num ponto só do centro, parecendo uma
concentração real quando era artefato de string.

O que torna a correção barata: depois de limpo, o nome quase sempre JÁ foi
consultado por outro estabelecimento da mesma rua que não trazia o qualificador.
Dos 571 logradouros limpos, 360 já estavam no cache.

ESCOPO DE USO
-------------
Em uso por geocodifica_ampliacao.py (reuso, logística reversa e remanufatura).

A base de RESÍDUOS tem o mesmo defeito em 117 estabelecimentos (109 deles caíram
para coordenada de CEP por causa disso), mas geocodifica.py ainda NÃO usa esta
função: mudar a chave de lá invalidaria o cache daqueles registros e exigiria
refazer a cadeia inteira a jusante (geocodifica_cep -> enriquece -> KPIs) para
ganhar 0,7% da base. Fica como pendência declarada, não como armadilha: enquanto
geocodifica.py não adotar isto, o cache dele continua coerente com a chave dele.
"""
import re

# " - DE ...", " - ATE ...", " - LADO ...", " - ZONA ..." e tudo que vem depois.
# Ancorado em " - " porque o hífen cercado de espaços é o separador que a Receita
# usa para o qualificador; um hífen dentro do nome ("ERNESTO SILVA-MOTA") não casa.
_FAIXA = re.compile(r'\s+-\s+(DE|ATE|ATÉ|LADO|ZONA)\b.*$', re.IGNORECASE)

# "QUADRA" solto no fim, sem número: é o cabeçalho da quadra, não parte do nome.
# "RUA DAS QUADRAS" não casa (plural), nem "QUADRA 5" (o número está noutro campo).
_QUADRA = re.compile(r'\s+QUADRA$', re.IGNORECASE)


def logradouro(nome):
    """Nome da rua sem o qualificador de faixa. Devolve o original se nada casar."""
    n = _QUADRA.sub('', _FAIXA.sub('', (nome or '').strip()))
    n = re.sub(r'\s+', ' ', n).strip(' -,')
    # Se a limpeza esvaziou o campo, o qualificador ERA o nome todo: devolver o
    # original é menos pior do que consultar string vazia.
    return n or (nome or '').strip()


if __name__ == '__main__':
    casos = [
        ('RUA PARANA - DE 1768/1769 AO FIM', 'RUA PARANA'),
        ('JOAO GOMES GUIMARAES - ATE 248 - LADO PAR', 'JOAO GOMES GUIMARAES'),
        ('ALBERTO SANTOS DUMONT - DE 251 A 329 - LADO IMPAR', 'ALBERTO SANTOS DUMONT'),
        ('RIMA - ZONA RURAL', 'RIMA'),
        ('DONA MARIETA FRANCA QUADRA', 'DONA MARIETA FRANCA'),
        ('SETE DE SETEMBRO', 'SETE DE SETEMBRO'),        # intacto
        ('ERNESTO SILVA-MOTA', 'ERNESTO SILVA-MOTA'),    # hífen sem espaços: intacto
        ('DAS QUADRAS', 'DAS QUADRAS'),                  # plural: intacto
        ('ZONA RURAL', 'ZONA RURAL'),                    # viraria vazio: intacto
        ('', ''),
    ]
    erros = 0
    for entrada, esperado in casos:
        obtido = logradouro(entrada)
        ok = obtido == esperado
        erros += not ok
        print(f"{'ok ' if ok else 'ERRO'} {entrada!r} -> {obtido!r}"
              + ('' if ok else f' (esperado {esperado!r})'))
    raise SystemExit(1 if erros else 0)
