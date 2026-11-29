#!/usr/bin/env python3
"""Um pictograma para cada tipo de atividade do mapa.

POR QUE EXISTE
--------------
O popup identificava a iniciativa só por texto. A alternativa testada em
21/11/2026 — buscar o logo real da empresa pelo domínio do e-mail — foi medida e
descartada: cobriria 0,4% dos pontos e, pior, cerca de um terço mostraria o logo
do CONTADOR do MEI, não o da empresa (o domínio `maismei.com.br` sozinho aparece
em 553 empresas). Logo errado no pin de uma empresa é erro de dado.

Um pictograma por tipo de atividade resolve o que o logo resolveria — dar
identidade visual ao ponto — com cobertura de 100%, poucos KB e nenhum risco de
atribuição errada ou de marca de terceiro.

COMO É DESENHADO
----------------
Cada ícone é um `<symbol>` de viewBox 0 0 24 24, traçado (sem preenchimento),
com espessura e terminações iguais em todos. Declarados UMA vez no documento e
reaproveitados por `<use>`, então 84 mil pontos custam o mesmo que um.

A cor vem da própria categoria, a mesma da legenda e do ponto no mapa: o ícone
reforça a leitura em vez de introduzir um código novo. Por isso ele aparece
também na lista de camadas — um pictograma que só existe no popup é decoração,
porque ninguém aprendeu o que ele significa.

AS CHAVES são as mesmas de CAMADAS, CICLOS e REUSO_GRUPOS em dados_app.py. A
conferência no fim deste arquivo aborta se alguma categoria ficar sem ícone.
"""

# ------------------------------------------------- camadas da cadeia de resíduo
ICONES = {
    # caminhão de coleta
    'coleta': '<path d="M2 8h11v9H2z"/><path d="M13 11h4l4 4v2h-8z"/>'
              '<circle cx="6" cy="19" r="2"/><circle cx="16.5" cy="19" r="2"/>'
              '<path d="M8 19h6.5"/>',

    # funil de triagem: entra tudo em cima, sai separado embaixo
    'triagem': '<path d="M3 4h18l-7 8v8l-4 2v-10z"/>',

    # meia-volta: o material voltando à cadeia produtiva.
    # A primeira versão era uma seta circular com uma caixa dentro; no tamanho do
    # popup a caixa sumia e o conjunto lia como botão de gravar.
    'logistica_reversa': '<path d="M3.5 8h11a5.75 5.75 0 0 1 0 11.5H7"/>'
                         '<path d="M7.5 3.5L3 8l4.5 4.5"/>',

    # roda/rotor: peça mecânica recondicionada (pneus, motores, baterias)
    'remanufatura': '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3"/>'
                    '<path d="M12 3.5v5M12 15.5v5M3.5 12h5M15.5 12h5"/>',

    # broto: matéria orgânica / compostagem
    'organicos': '<path d="M12 20v-8"/><path d="M12 13C8.7 13 6 10.3 6 7c3.3 0 6 2.7 6 6z"/>'
                 '<path d="M12 14c3.3 0 6-2.7 6-6-3.3 0-6 2.7-6 6z"/><path d="M5 20h14"/>',

    # célula de disposição com estratos de material.
    # Antes era um monte trapezoidal sobre uma linha de chão: achatado demais, lia
    # como ponte ou mesa.
    'tratamento': '<path d="M3.5 7.5h17v11a2.5 2.5 0 0 1-2.5 2.5h-12a2.5 2.5 0 0 1-2.5-2.5z"/>'
                  '<path d="M7 12h10"/><path d="M7 16.5h6.5"/>',

    # gota com verificação: descontaminação
    'descontaminacao': '<path d="M12 3c4 5 6 8 6 10.5a6 6 0 0 1-12 0C6 11 8 8 12 3z"/>'
                       '<path d="M9.5 13.5l1.8 1.8 3.4-3.6"/>',

    # ------------------------------------------------------ ciclo biológico
    # bolhas subindo: gás
    'biogas': '<circle cx="8" cy="17.5" r="2.5"/><circle cx="14.5" cy="12" r="3.2"/>'
              '<circle cx="10" cy="6.5" r="2"/>',

    # chama: queima de biomassa
    'biomassa': '<path d="M12 21a6 6 0 0 0 6-6c0-4-3-6-4.5-9C13 9 11 9.5 10 8c-1 2-4 3.5-4 7a6 6 0 0 0 6 6z"/>'
                '<path d="M12 21a2.8 2.8 0 0 0 2.8-2.8c0-1.8-1.4-2.4-2.8-4.2-1.4 1.8-2.8 2.4-2.8 4.2A2.8 2.8 0 0 0 12 21z"/>',

    # ---------------------------------------------------------- reuso e reparo
    # aparelho eletrônico
    'eletro': '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/>'
              '<path d="M10.5 5.5h3"/><path d="M10 18.5h4"/>',

    # etiqueta de preço: comércio de usados
    'usados': '<path d="M11.5 2.5H21v9.5l-9.8 9.8a1.5 1.5 0 0 1-2.1 0l-7.4-7.4a1.5 1.5 0 0 1 0-2.1z"/>'
              '<circle cx="17" cy="7" r="1.6"/>',

    # bolsa: objetos pessoais (calçados, bolsas, relógios, jóias)
    'pessoais': '<path d="M3.5 8h17l-1.3 12.5a1 1 0 0 1-1 .9H5.8a1 1 0 0 1-1-.9z"/>'
                '<path d="M8.5 10.5V7a3.5 3.5 0 0 1 7 0v3.5"/>',

    # poltrona: mobiliário
    'mobiliario': '<path d="M6.5 11V6.5a2.5 2.5 0 0 1 5 0"/><path d="M12.5 6.5a2.5 2.5 0 0 1 5 0V11"/>'
                  '<rect x="4" y="11" width="16" height="6" rx="1.5"/>'
                  '<path d="M7 17v3.5M17 17v3.5"/>',

    # bicicleta: veículos não-motorizados. O grupo saiu do recorte em 26/11/2026
    # (ver EXCLUIDOS em cnaes_circulares.py); o ícone fica para o caso de voltar
    'mobilidade': '<circle cx="5.5" cy="16.5" r="3.8"/><circle cx="18.5" cy="16.5" r="3.8"/>'
                  '<path d="M5.5 16.5l4-8h5l4 8"/><path d="M9.5 8.5h5.5"/><path d="M12 16.5h6.5"/>',

    # chave de boca: reparo em geral
    'outros_reparo': '<path d="M17.5 2.8a5.5 5.5 0 0 0-7.1 7.1L2.8 17.5v3.7h3.7l7.6-7.6a5.5 5.5 0 0 0 7.1-7.1l-3.3 3.3-2.8-.8-.8-2.8z"/>',
}

# compostagem (tema Ciclo biológico) e orgânicos (tema Tratamento) são a mesma
# coisa vista de dois ângulos — o broto serve aos dois, e repetir o desenho só
# criaria a chance de eles divergirem
ICONES['compostagem'] = ICONES['organicos']


def simbolos():
    """Bloco <svg> com todos os símbolos, para ir uma vez só no documento."""
    partes = ''.join(
        f'<symbol id="ic-{k}" viewBox="0 0 24 24">{v}</symbol>'
        for k, v in sorted(ICONES.items()))
    return (f'<svg aria-hidden="true" style="position:absolute;width:0;height:0;'
            f'overflow:hidden"><defs>{partes}</defs></svg>')


def use(chave, classe='ic'):
    """Referência a um símbolo já declarado."""
    if chave not in ICONES:
        return ''
    return f'<svg class="{classe}" aria-hidden="true"><use href="#ic-{chave}"/></svg>'


def confere(camadas, ciclos, reuso_grupos):
    """Aborta se alguma categoria do mapa ficou sem ícone.

    Sem isto, acrescentar uma camada nova renderia um disco vazio no popup — e
    um disco vazio não dá erro, só fica errado em silêncio.
    """
    faltam = [k for k in list(camadas) + list(ciclos) + list(reuso_grupos)
              if k not in ICONES]
    if faltam:
        raise SystemExit(f'ABORTADO: categorias sem ícone em icones.py: {faltam}')
    sobram = [k for k in ICONES
              if k not in set(camadas) | set(ciclos) | set(reuso_grupos)]
    return sobram


if __name__ == '__main__':
    from dados_app import CAMADAS, CICLOS, REUSO_GRUPOS
    sobram = confere(CAMADAS, CICLOS, REUSO_GRUPOS)
    print(f'{len(ICONES)} ícones, cobrindo {len(CAMADAS)} camadas, '
          f'{len(CICLOS)} ciclos e {len(REUSO_GRUPOS)} grupos de reuso')
    if sobram:
        print(f'  sem uso no mapa: {sobram}')
    print(f'  bloco de símbolos: {len(simbolos()):,} bytes'.replace(',', '.'))
