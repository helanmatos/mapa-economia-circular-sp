#!/usr/bin/env python3
"""Converte as quatro páginas da primeira entrega em redirecionamentos.

POR QUE ESTE ARQUIVO EXISTE
---------------------------
A entrega de julho/2026 publicou quatro endereços próprios que continuaram no ar
depois de o mapa ser refeito:

    mapa_calor.html, mapa_economia_circular.html, mapa_hub_circular.html
    e relatorio_mapa_economia_circular.pdf

Eles não foram apagados de propósito: os links circularam em e-mail e
apresentação, e um deles está citado no documento de escopo do cliente (o
`mapa_calor.html`, na lista de entregáveis da especialista). Apagar devolveria
404 para quem clicasse.

O problema é que estavam congelados na base de julho e mostravam 8.958
estabelecimentos, contra os 24.171 que o mapa mostrava no mesmo escopo na
medição de 30/11/2026 — pouco mais de um terço. Alguém abrindo um deles durante
a apresentação veria um número que contradiz o telão.

QUAL NÚMERO VAI NO AVISO
------------------------
O aviso compara o número da primeira entrega com o que o visitante encontra na
tela ao cair no mapa — a cadeia de resíduos — e NÃO com a soma dessa cadeia mais
a camada opcional de Reuso. O motivo é que a camada de Reuso vem DESLIGADA:
prometer a soma e entregar uma tela que mostra menos recriaria, invertido, o
problema que este arquivo existe para resolver. A camada aparece no aviso como o
que ela é — opcional, e à parte.

A lição não depende do tamanho da camada: o número prometido é o que a TELA
mostra, não o que o dataset soma. Por isso nenhuma cifra vai escrita à mão NO
QUE É PUBLICADO: as três páginas e o PDF recebem números medidos a cada execução
(ver main(), que os tira de dados_app.carrega(); os totais da ampliação vivem em
ampliacao_numeros.py).

AS CIFRAS DESTA DOCSTRING SÃO OUTRA COISA
-----------------------------------------
Até 30/11/2026 este cabeçalho afirmava que "nenhuma das cifras está escrita
neste texto". Não era verdade: três estão, e continuam, porque descrevem o
passado ou o motivo de o arquivo existir — e porque docstring de módulo não
aceita interpolação (um f-string na primeira linha deixa de ser docstring).
Nenhuma delas chega ao conteúdo publicado. São estas:

  8.958 ... medição CONGELADA do commit 02634dd, o ponto do histórico em que as
            quatro páginas da primeira entrega ainda estavam íntegras. Não muda
            mais. O mesmo valor está em N_ANTIGO_ESPERADO e é reconferido contra
            o git a cada execução por confere_numero_antigo(), que aborta a
            geração se divergir — é o único literal com trava automática.
  24.171 .. quanto a cadeia de resíduos mostrava na medição de 30/11/2026, aqui
            só para dar a ordem de grandeza da comparação. Esse número MUDA a
            cada reprocessamento: o que vai ao ar é o n_hoje medido na execução,
            não este. Se divergirem, o certo é o medido, e esta data é o aviso.
  58.647 .. tamanho da camada ANTES do corte de 29/11/2026 (ver o parágrafo
            seguinte). Estado anterior, datado, mantido como registro histórico.

Qualquer cifra nova que se queira acrescentar aqui tem de cair numa destas duas
caixas: ou é um ponto imutável do histórico, ou vem datada. A regra do projeto
— número publicado sai de função que o apura — vale sem exceção para o texto
que as páginas e o PDF entregam.

ATUALIZADO EM 29/11/2026: até essa data a camada se chamava "reuso e reparo" e
tinha 58.647 pontos, porque incluía a divisão 95 do CNAE (reparação). A divisão
saiu por decisão de escopo e sobrou a ponta de reuso propriamente dita — bem
menor que a cadeia de resíduos, e não mais múltiplos dela. A regra acima não
mudou com isso, mas a prosa mudou: qualquer frase que descrevesse a camada como
maior que a base de resíduos ficou falsa e não pode voltar.

A solução é a terceira via: o endereço continua respondendo, mas entrega o mapa
atual em vez do conteúdo velho. Nenhum link quebra e o número velho sai de
circulação.

ONDE CADA UM VAI CAIR
---------------------
Não serve mandar tudo para a raiz. Quem clicou em "Mapa de calor" precisa cair
no mapa de calor, senão conclui que o recurso foi removido. Por isso o mapa
passou a aceitar `?tema=` e `?modo=` (ver o bloco "vista por URL" em
gerar_app.py) e cada página antiga aponta para o seu equivalente atual.

O PDF É O CASO DIFERENTE
------------------------
PDF não redireciona: não existe meta refresh em PDF e trocar o conteúdo por HTML
faria o navegador tentar renderizar HTML como PDF. Então aqui ele é substituído
por um aviso de uma página, com link clicável para os documentos atuais.

O original NÃO é republicado em outro nome — isso só mudaria de endereço o
número velho, que é justamente o que se quer tirar de circulação. Ele fica no
histórico do git, que é onde um entregável superado pertence, e o aviso diz o
comando exato para recuperá-lo.
"""
import io
import json
import os
import subprocess

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import dados_app

_DIR_FONTES = '/System/Library/Fonts/Supplemental'
for _nome, _arq in [('Corpo', 'Arial.ttf'), ('Corpo-Negrito', 'Arial Bold.ttf'),
                    ('Corpo-Italico', 'Arial Italic.ttf'),
                    ('Corpo-NegritoItalico', 'Arial Bold Italic.ttf')]:
    pdfmetrics.registerFont(TTFont(_nome, f'{_DIR_FONTES}/{_arq}'))
addMapping('Corpo', 0, 0, 'Corpo')
addMapping('Corpo', 1, 0, 'Corpo-Negrito')
addMapping('Corpo', 0, 1, 'Corpo-Italico')
addMapping('Corpo', 1, 1, 'Corpo-NegritoItalico')

BASE = 'https://helanmatos.github.io/mapa-economia-circular-sp'

# O commit onde as quatro páginas da primeira entrega ainda estavam íntegras.
# Fica fixo de propósito: é um ponto imutável do histórico, e é o que torna o
# número de 2026-07 auditável depois de os arquivos serem sobrescritos.
COMMIT_CONGELADO = '02634dd'

# Medido, não digitado: 8.958 é o que `grep -o '"Point"'` conta nos três HTML
# daquele commit. O valor abaixo é conferido contra o git a cada execução e a
# geração aborta se divergir — ver confere_numero_antigo().
N_ANTIGO_ESPERADO = 8958

PAGINAS = [
    {
        'arquivo': 'mapa_calor.html',
        'titulo': 'Mapa de calor',
        'destino': './?tema=tratamento&modo=calor',
        'equivalente': 'o mesmo recurso está no botão <b>Densidade</b> da aba '
                       '<b>Tratamento de resíduos</b>',
    },
    {
        'arquivo': 'mapa_economia_circular.html',
        'titulo': 'Mapa de pontos',
        'destino': './?tema=tratamento',
        'equivalente': 'o mapa de pontos virou a aba <b>Tratamento de resíduos</b>, '
                       'agora com sete camadas combináveis',
    },
    {
        'arquivo': 'mapa_hub_circular.html',
        'titulo': 'Hub Circular por região',
        'destino': './?tema=hub',
        'equivalente': 'o Hub virou a aba inicial <b>Hub Circular</b>, com '
                       'detalhamento até a empresa',
    },
]

PDF_ANTIGO = 'relatorio_mapa_economia_circular.pdf'


def confere_numero_antigo():
    """Conta os pontos das páginas congeladas no git e confronta com o esperado.

    Serve de trava: se alguém mudar N_ANTIGO_ESPERADO sem medir, ou apontar o
    COMMIT_CONGELADO para outro lugar, a geração para em vez de publicar um
    número inventado. Se o git não estiver disponível, segue com o valor
    registrado e avisa — o aviso é melhor que abortar a publicação inteira.
    """
    try:
        bruto = subprocess.run(
            ['git', 'show', f'{COMMIT_CONGELADO}:mapa_calor.html'],
            capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        print(f'  aviso: não foi possível medir no git ({e}); '
              f'usando o valor registrado {N_ANTIGO_ESPERADO}')
        return N_ANTIGO_ESPERADO
    medido = bruto.count(b'"Point"')
    if medido != N_ANTIGO_ESPERADO:
        raise SystemExit(
            f'ABORTADO: as páginas de {COMMIT_CONGELADO} têm {medido} pontos, '
            f'mas N_ANTIGO_ESPERADO diz {N_ANTIGO_ESPERADO}. '
            f'Meça antes de publicar.')
    return medido


def milhar(n):
    return f'{n:,}'.replace(',', '.')


# O nome e o conteúdo da camada opcional saem de dados_app.REUSO_GRUPOS, a mesma
# estrutura que desenha a interface — assim o aviso não pode descrever uma camada
# que o mapa já não tem. Virou função em 29/11/2026: o texto trazia "reuso e
# reparo" à mão, e quando a divisão 95 (reparação) saiu do recorte por decisão de
# escopo, as três páginas no ar passaram a prometer oficinas de conserto que a
# camada não tem mais. Sobrou um balde só, em vez dos cinco de antes.
def conteudo_reuso():
    nomes = [v['nome'] for v in dados_app.REUSO_GRUPOS.values()]
    if len(nomes) > 1:
        texto = ', '.join(nomes[:-1]) + ' e ' + nomes[-1]
    else:
        texto = nomes[0]
    # os nomes vêm capitalizados para a legenda; aqui entram no meio da frase
    return texto[0].lower() + texto[1:]


MOLDE = '''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<!-- noindex: o endereço continua valendo para quem tem o link, mas não deve
     aparecer em busca concorrendo com o mapa atual -->
<meta name="robots" content="noindex,follow">
<title>__TITULO__ — Mapa da Economia Circular de SP</title>
<link rel="canonical" href="__CANONICA__">
<!-- fallback para navegador sem JavaScript; o replace() abaixo chega primeiro -->
<meta http-equiv="refresh" content="0;url=__DESTINO_ATTR__">
<script>
/* replace() e não href: não deixa uma entrada no histórico, então o botão
   "voltar" leva de onde a pessoa veio e não de volta para este redirecionamento */
location.replace(__DESTINO_JSON__);
</script>
<style>
  :root{color-scheme:light dark}
  body{margin:0;min-height:100vh;display:flex;align-items:center;
       justify-content:center;padding:24px;box-sizing:border-box;
       font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;
       background:#fff;color:#222}
  main{max-width:34em}
  h1{font-size:1.3rem;margin:0 0 .7em;color:#1B5E20}
  p{margin:0 0 1em}
  a.botao{display:inline-block;background:#1B5E20;color:#fff;text-decoration:none;
          padding:11px 18px;border-radius:6px;font-weight:700}
  .nota{font-size:.85rem;color:#666}
  @media (prefers-color-scheme:dark){
    body{background:#141414;color:#e8e8e8}
    h1{color:#8BC34A}
    a.botao{background:#8BC34A;color:#102a10}
    .nota{color:#9a9a9a}
  }
</style>
</head>
<body>
<main>
  <h1>Esta página foi substituída</h1>
  <p>O <b>__TITULO__</b> era da primeira entrega (julho/2026) e mostrava
     <b>__N_ANTIGO__</b> estabelecimentos. O mapa atual tem <b>__N_HOJE__</b> no
     mesmo escopo &mdash; mais a camada opcional <b>Reuso</b>, com
     <b>__N_REUSO__</b> pontos de __CONTEUDO_REUSO__, que vem desligada &mdash; e
     __EQUIVALENTE__.</p>
  <p><a class="botao" href="__DESTINO_ATTR__">Abrir o mapa atual</a></p>
  <p class="nota">Você deveria ter sido levado para lá automaticamente. Se está
     lendo isto, o redirecionamento não funcionou neste navegador.</p>
</main>
</body>
</html>
'''


def escreve_htmls(n_antigo, n_hoje, n_reuso):
    for p in PAGINAS:
        # o & do segundo parâmetro precisa virar &amp; em atributo HTML (href,
        # content), e precisa ficar CRU dentro do <script> — por isso dois
        # marcadores diferentes, e não um replace só
        attr = p['destino'].replace('&', '&amp;')
        canonica = f"{BASE}/{p['destino'].lstrip('./')}".replace('&', '&amp;')
        html = (MOLDE
                .replace('__TITULO__', p['titulo'])
                .replace('__DESTINO_JSON__', json.dumps(p['destino']))
                .replace('__DESTINO_ATTR__', attr)
                .replace('__CANONICA__', canonica)
                .replace('__EQUIVALENTE__', p['equivalente'])
                .replace('__N_ANTIGO__', milhar(n_antigo))
                .replace('__N_HOJE__', milhar(n_hoje))
                .replace('__N_REUSO__', milhar(n_reuso))
                .replace('__CONTEUDO_REUSO__', conteudo_reuso()))
        io.open(p['arquivo'], 'w', encoding='utf-8').write(html)
        print(f"  {p['arquivo']:34} -> {p['destino']}  ({len(html):,} bytes)")


def escreve_pdf(n_antigo, n_hoje, n_reuso):
    doc = SimpleDocTemplate(PDF_ANTIGO, pagesize=A4,
                            leftMargin=2.3 * cm, rightMargin=2.3 * cm,
                            topMargin=2.3 * cm, bottomMargin=2.2 * cm,
                            title='Relatório da primeira entrega — substituído',
                            author='Mapa da Economia Circular do Estado de São Paulo')
    h1 = ParagraphStyle('h1', fontName='Corpo-Negrito', fontSize=16, leading=20,
                        textColor=colors.HexColor('#1B5E20'), spaceAfter=14)
    corpo = ParagraphStyle('corpo', fontName='Corpo', fontSize=10.5, leading=15.5,
                           spaceAfter=9)
    nota = ParagraphStyle('nota', parent=corpo, fontSize=9.2, leading=13,
                          textColor=colors.HexColor('#555'))
    cel = ParagraphStyle('cel', fontName='Corpo', fontSize=9.5, leading=13)
    cel_b = ParagraphStyle('cel_b', parent=cel, fontName='Corpo-Negrito')

    def lk(url, texto):
        return f'<a href="{url}" color="#0B5394"><u>{texto}</u></a>'

    s = []
    s.append(Paragraph('Este relatório foi substituído', h1))
    s.append(Paragraph(
        'Você abriu o <b>relatório da primeira entrega</b> (Entrega 1, 30/06/2026). '
        f'Ele descrevia uma base de <b>{milhar(n_antigo)}</b> estabelecimentos de '
        'coleta, tratamento e reciclagem de resíduos.', corpo))
    s.append(Paragraph(
        f'O mapa hoje tem <b>{milhar(n_hoje)}</b> estabelecimentos e usinas no mesmo '
        f'escopo, mais a camada opcional <b>Reuso</b> &mdash; {milhar(n_reuso)} pontos '
        f'de {conteudo_reuso()} &mdash;, que vem desligada. Cobre cinco temas e teve '
        'correções de método que mudam números publicados. <b>Não use este documento '
        'como referência.</b>',
        corpo))
    s.append(Spacer(1, 6))
    s.append(Paragraph('Os documentos atuais', ParagraphStyle(
        'h2', fontName='Corpo-Negrito', fontSize=12, leading=16,
        textColor=colors.HexColor('#1B5E20'), spaceAfter=8)))

    linhas = [[Paragraph('Documento', cel_b), Paragraph('Para quê', cel_b)]]
    for url, nome, para in [
        (f'{BASE}/', 'O mapa', 'a ferramenta em si, cinco temas'),
        (f'{BASE}/guia_de_acesso_mapa_economia_circular.pdf', 'Guia de acesso',
         'qual link abrir e de onde vêm os dados'),
        (f'{BASE}/relatorio_entrega_mapa_economia_circular.pdf', 'Relatório de entrega',
         'o que foi construído e o que falta'),
        (f'{BASE}/documento_completo_mapa_economia_circular.pdf', 'Documento técnico',
         'método, fontes e limitações'),
        (f'{BASE}/analise_estrategica_mapa_economia_circular.pdf', 'Análise estratégica',
         'leitura dos achados para decisão'),
    ]:
        linhas.append([Paragraph(lk(url, nome), cel), Paragraph(para, cel)])
    t = Table(linhas, colWidths=[6.0 * cm, 9.4 * cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E8F5E9')),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#C8D6C8')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    t.hAlign = 'CENTER'
    s.append(t)
    s.append(Spacer(1, 14))
    s.append(Paragraph(
        'O documento original não foi republicado em outro endereço: isso apenas '
        'mudaria de lugar o número desatualizado. Ele está preservado no histórico '
        'do repositório e pode ser recuperado com '
        f'<font face="Courier" size="8.5">git show {COMMIT_CONGELADO}:{PDF_ANTIGO} '
        f'&gt; original.pdf</font> em '
        + lk('https://github.com/helanmatos/mapa-economia-circular-sp',
             'github.com/helanmatos/mapa-economia-circular-sp') + '.', nota))
    doc.build(s)
    print(f'  {PDF_ANTIGO:34} -> aviso de 1 página ({os.path.getsize(PDF_ANTIGO):,} bytes)')


def main():
    n_antigo = confere_numero_antigo()
    D = dados_app.carrega()
    _p = [f['properties'] for f in D['pontos']['features']]
    # n_hoje é só a camada que o mapa abre mostrando — é com ela que o 8.958 da
    # primeira entrega se compara, e é ela que o visitante vê na tela. O Reuso
    # entra separado porque a camada vem desligada (ver docstring).
    n_hoje = len(_p)
    n_reuso = len(D['pontos_reuso']['features'])
    print(f'primeira entrega: {milhar(n_antigo)} pontos '
          f'(medido em {COMMIT_CONGELADO})   hoje: {milhar(n_hoje)} '
          f'(+ {milhar(n_reuso)} de reuso, camada desligada)')
    escreve_htmls(n_antigo, n_hoje, n_reuso)
    escreve_pdf(n_antigo, n_hoje, n_reuso)


if __name__ == '__main__':
    main()
