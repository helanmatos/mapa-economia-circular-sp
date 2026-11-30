# A nova verdade — corte da divisão 95 (reparo), 29/11/2026

Especificação única para atualizar a prosa dos documentos. **Leia inteiro antes de editar.**

## O que mudou, em uma frase

A camada que se chamava **"Reuso e reparo"** perdeu a divisão 95 do CNAE
(reparação de objetos pessoais e domésticos) por decisão de escopo. Passou a se
chamar **"Reuso"** e tem só o comércio de usados e de peças recuperadas.

## Números — o antes e o depois

| | Antes (até 29/11) | Agora |
|---|---|---|
| nome da camada / aba | "Reuso e reparo" | **"Reuso"** |
| CNAEs na camada | 10 | **3** |
| grupos na interface | 5 baldes | **1** ("Comércio de usados e peças recuperadas") |
| estabelecimentos na camada | 58.647 no mapa | **14.211 no mapa** (14.224 na base, 13 sem coordenada) |
| CNAEs no mapa inteiro | 27 | **20** |
| ampliação (as 3 categorias) | 67.256 | **22.796** |
| municípios alcançados pela camada | 602 | **RECALCULAR — não usar 602** |
| núcleo de resíduos (NÃO mudou) | 24.171 | 24.171 |
| soma núcleo + camada | 82.818 | **38.382** |

O que saiu: **44.436 estabelecimentos, 75,8% da camada.**

## Por que saiu (use esta justificativa, não invente outra)

O documento de escopo da especialista foi medido palavra por palavra:
- **"reuso": 5 menções** — inclusive na lista "Categorias sugeridas: Reuso,
  Reciclagem, Remanufatura, Bioeconomia, Logística…" e no pedido de "% por tipo
  (reciclagem vs. reuso etc.)"
- **reparo, reparação, conserto, manutenção, oficina, usado: 0 menções**

Tecnicamente a inclusão se sustentava (reparar é **R4 no esquema dos 9R**), então
é exclusão **de escopo, não de dado**, e é reversível em duas linhas.

⚠️ **ATRIBUIÇÃO**: a ordem reuso-antes-de-reciclar é do **esquema dos 9R**
(R3 reuso / R4 reparo antes de R8 reciclagem). **Nunca** escreva "ordem da ISO"
nem "hierarquia da ISO" para isso. A ISO 59000 é usada neste projeto só para as
**seis categorias**.

## O custo do corte — precisa aparecer, não esconder

**29.554 dos 44.436** (dois terços do corte) eram o setor **Eletroeletrônicos da
PNRS** — CNAEs 9512-6/00 (16.180) e 9521-5/00 (13.374). Com a saída, nenhum CNAE
do mapa carrega mais esse rótulo.

Consequência textual obrigatória: onde um documento listava os setores da PNRS
recuperados como **"pneus, eletroeletrônicos e baterias"**, agora são
**"pneus e baterias"**. A função `SETORES_PNRS_RECUPERADOS` em
`ampliacao_numeros.py` já reflete isso — prefira interpolar a constante a
escrever a lista à mão.

A **categoria Logística reversa NÃO foi afetada**: tem CNAEs próprios de atacado
de sucata (4687-7/01, 4687-7/02, 4687-7/03).

## Afirmações que ficaram FALSAS e têm de sair

| Frase proibida | Por quê |
|---|---|
| "quatro vezes a base de resíduos inteira" | eram 58.647 contra 24.171; agora são 14.211, **menor** que a base |
| "60 mil" / "58.647" como tamanho ATUAL da camada | é 14.211; o 58.647 só pode aparecer como estado passado, datado |
| "oficinas de conserto" como conteúdo da camada | não há mais oficina nenhuma nela |
| "cinco grupos combináveis" | é um grupo só |
| "em 602 municípios" | recorte mudou; recalcular ou omitir |
| "pneus, eletroeletrônicos e baterias" | eletroeletrônicos saiu |
| "96,5% microempresas" | era da camada antiga; recalcular se for citar |
| "Reuso e reparo" como nome | é "Reuso" |
| "um sapateiro é economia circular" | sapateiro saiu da camada; o exemplo vivo agora é ferro-velho / brechó |

## A fonte única dos números e da prosa

`ampliacao_numeros.py` já foi corrigido e **deriva tudo do CSV filtrado pelo
recorte vigente**. Use as constantes e os parágrafos prontos dele; não escreva
cifra à mão:

- `AMP.REUSO` → 14.224 (na base) · `AMP.MAPEADO_REUSO` → 14.211 (no mapa)
- `AMP.TOTAL` → 22.796 · `AMP.N_CNAES` → 20
- `AMP.SETORES_PNRS_RECUPERADOS` → ('pneus', 'baterias')
- `AMP.paragrafo_resultado()`, `AMP.paragrafo_criterio()`, `AMP.paragrafo_exclusao()`
- **`AMP.paragrafo_corte_reparo()`** — NOVO: conta a história completa do corte,
  com os números do estado anterior. Use-o onde o documento precisa explicar a
  mudança, em vez de reescrever a explicação.

Regra de ferro do projeto, já registrada no README: **se um número aparece num
documento gerado, ele sai de uma função que o apura, nunca de um literal.**

## Como validar o seu arquivo

```bash
cd /Users/helan/Documents/Claudinho/projetos/senac
.venv/bin/python <seu_gerador>.py
```

Tem de rodar sem erro. Depois confira que o texto gerado não contém nenhuma das
frases proibidas da tabela acima.

**NÃO** edite nenhum arquivo além do que lhe foi designado — outros agentes estão
trabalhando nos vizinhos ao mesmo tempo, e `ampliacao_numeros.py`,
`cnaes_circulares.py`, `dados_app.py` e `gerar_app.py` **já estão prontos e não
devem ser tocados**.
