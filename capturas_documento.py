#!/usr/bin/env python3
"""Gera as capturas de tela usadas no relatório de entrega.

Usa o Chrome já instalado na máquina via Playwright (channel='chrome'), então não
baixa navegador nenhum. Requer o app servido localmente:

    python -m http.server 8765 --bind 127.0.0.1

Cada captura é um estado do app reproduzido por código — se o app mudar, basta
rodar de novo para o documento acompanhar.
"""
import os
import sys

from playwright.sync_api import sync_playwright

# A porta pode vir por argumento ou pela variável PORTA_APP, para aproveitar um
# servidor que já esteja rodando em vez de exigir um na 8765.
PORTA = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PORTA_APP', '8765')
URL = f'http://127.0.0.1:{PORTA}/index.html'
SAIDA = 'docs/capturas'
# 1.100 de altura, não 860: com o cartão de abertura e o rodapé de procedência
# (28/11/2026) o painel do Hub passou a ter 915 px de conteúdo, e a 860 a captura
# cortava a legenda de cobertura no meio — o documento mostrava uma tela que
# parecia quebrada. Medido: a 1.100 o painel cabe inteiro, sem rolagem.
VIEWPORT = {'width': 1400, 'height': 1100}

# (arquivo, descrição, JS que monta o estado)
CENARIOS = [
    ('01_hub_estado', 'Hub Circular — visão do estado', ''),
    ('02_hub_regiao', 'Hub Circular — região aberta nos municípios',
     "irRegiao('9ª Araçatuba');"),
    ('03_hub_municipio', 'Hub Circular — município com os estabelecimentos',
     "irRegiao('7ª Bauru'); irMunicipio('BAURU', 'Bauru');"),
    ('04_tratamento', 'Tratamento de resíduos — cinco camadas',
     "document.querySelector('[data-tema=\"tratamento\"]').click();"),
    ('05_ciclo', 'Ciclo biológico — potência por usina',
     "document.querySelector('[data-tema=\"biologico\"]').click();"),
    ('06_contexto', 'Contexto — IDHM por município',
     "document.querySelector('[data-tema=\"contexto\"]').click();"
     "document.querySelector('[data-ctxvar=\"idhm\"]').click();"),
    # as três fontes liberadas depois do defeso eleitoral
    ('07_rsu', 'Contexto — massa de RSU por município (CETESB)',
     "document.querySelector('[data-tema=\"contexto\"]').click();"
     "document.querySelector('[data-ctxvar=\"rsu\"]').click();"),
    ('08_seletiva', 'Contexto — cobertura de coleta seletiva (SINISA)',
     "document.querySelector('[data-tema=\"contexto\"]').click();"
     "document.querySelector('[data-ctxvar=\"seletiva\"]').click();"),
    ('09_cooperativas', 'Contexto — organizações de catadores (SINIR)',
     "document.querySelector('[data-tema=\"contexto\"]').click();"
     "document.querySelector('[data-ctxvar=\"cooperativas\"]').click();"),
    # ampliação de 21/11/2026
    ('10_reuso', 'Reuso e reparo — oficinas e comércio de usados',
     "document.querySelector('[data-tema=\"reuso\"]').click();"),
    ('11_industria', 'Contexto — polos industriais (CEMPRE/IBGE)',
     "document.querySelector('[data-tema=\"contexto\"]').click();"
     "document.querySelector('[data-ctxvar=\"industria\"]').click();"),
    ('12_tipo', 'Tratamento — colorido por tipo de organização',
     "document.querySelector('[data-tema=\"tratamento\"]').click();"
     "const s=document.querySelector('#cor-trat'); s.value='tipo';"
     "s.dispatchEvent(new Event('change'));"),
]


def espera_mapa(pg, ms=3500):
    """Espera a animação de enquadramento terminar e os tiles carregarem.

    O tema Reuso busca seus pontos por fetch na primeira abertura, então a espera
    padrão não basta: a captura sairia com o mapa vazio. Por isso a função também
    espera a flag `reusoCarregado` quando o tema é esse.
    """
    pg.wait_for_timeout(ms)
    if pg.evaluate('typeof tema !== "undefined" && tema === "reuso"'):
        for _ in range(60):
            if pg.evaluate('reusoCarregado'):
                break
            pg.wait_for_timeout(500)
        else:
            sys.exit('ERRO: o tema Reuso não terminou de baixar pontos_ampliacao.geojson')
        pg.wait_for_timeout(1500)
    for _ in range(20):
        if pg.evaluate('!map.isMoving() && map.areTilesLoaded()'):
            break
        pg.wait_for_timeout(500)
    pg.evaluate('map.triggerRepaint()')
    pg.wait_for_timeout(800)


def main():
    with sync_playwright() as p:
        nav = p.chromium.launch(channel='chrome', headless=True,
                                args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        for arquivo, descricao, js in CENARIOS:
            # página nova a cada cenário: nenhum estado herdado do anterior
            pg = nav.new_page(viewport=VIEWPORT, device_scale_factor=2)
            erros = []
            pg.on('pageerror', lambda e: erros.append(str(e)))
            pg.goto(URL, wait_until='domcontentloaded', timeout=90000)
            pg.wait_for_function('typeof map !== "undefined" && map.getLayer("ra-fill")',
                                 timeout=90000)
            espera_mapa(pg)
            if js:
                pg.evaluate(js)
                espera_mapa(pg)
            if erros:
                print(f'  ERRO em {arquivo}: {erros[0][:120]}')
                return 1
            destino = f'{SAIDA}/{arquivo}.jpg'
            pg.screenshot(path=destino, type='jpeg', quality=86)
            print(f'  {destino} — {descricao}')
            pg.close()
        nav.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
