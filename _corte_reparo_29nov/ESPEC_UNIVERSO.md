# O universo errado — correção de 30/11/2026

Especificação única. **Leia inteiro antes de editar.** Trabalhe APENAS no arquivo
que lhe foi designado: outros agentes estão nos vizinhos ao mesmo tempo.

## O defeito, em uma frase

Os documentos liam `cadastro_empresas_20260914.csv` **inteiro** — 83.338 empresas,
a extração completa, ainda com a divisão 95 de reparo dentro — e publicavam o
resultado como se fosse o perfil da base do mapa. A base do mapa tem **37.356
empresas**.

É o mesmo defeito que `ampliacao_numeros._conta` já corrigiu do lado dele: ler o
CSV inteiro quando quem manda no recorte é `cnaes_circulares.TODOS`.

## A tabela medida — antes e depois

| afirmado nos documentos | medido no recorte vigente |
|---|---|
| universo de **83.338** empresas | **37.356** empresas (38.167 estabelecimentos) |
| 99,5% privadas | **98,9%** (36.930) |
| 92,7% microempresas | **87,5%** (32.690) |
| 83,8% capital até R$ 50 mil | **75,3%** (28.121) |
| 356 cooperativas, 0,4% do universo | **355**, e **1,0%** do universo |
| 66 do terceiro setor | **64** |
| 7 públicas | **7** (não mudou) |
| "1 resultado em 83.338, e esse é falso positivo" | **0** — ver abaixo |
| `maismei.com.br` em **553** empresas | **219** estabelecimentos |
| "os 14.211 foram localizados pelo nome da rua" | **11.864 (83,5%)**; 2.347 (16,5%) vieram do CEP |

### O caso da academia merece cuidado

O único achado da heurística na extração inteira era uma empresa de CNAE
**9529105** (reparação de bicicletas) — que saiu justamente no corte. No recorte
vigente a busca não encontra **nada**.

Isso **reforça** a conclusão em vez de enfraquecê-la: antes era "1 achado, e é
falso positivo"; agora é "nenhum achado". Não escreva como se a mudança fosse uma
perda. E **não** diga mais "1 resultado em 83.338".

### O caso do CPF merece cuidado

"17.285 de 83.338 (20,7%)" **não é falso** — descreve a LIMPEZA, que roda na
origem, sobre a extração inteira, antes de qualquer recorte. O arquivo bruto de
EMPRESAS da Receita não fica versionado, então não há como recontar sobre o
recorte. O que está errado é apresentar 83.338 como se fosse o tamanho da base.

Use `CAD.paragrafo_cpf()`, que já diz explicitamente que os dois números são da
extração, não da base publicada.

## A fonte única — não escreva cifra à mão

Existe um módulo novo, `cadastro_numeros.py`, já pronto, conferido e **que não
deve ser editado por você**. Importe:

```python
import cadastro_numeros as CAD
```

Constantes: `CAD.N_EMPRESAS` (37.356) · `CAD.N_ESTABELECIMENTOS` (38.167) ·
`CAD.PRIVADAS` · `CAD.MICROEMPRESAS` · `CAD.CAPITAL_ATE_50K` ·
`CAD.COOPERATIVAS` · `CAD.TERCEIRO_SETOR` · `CAD.PUBLICAS` · `CAD.ACADEMIA` ·
`CAD.EMAILS_CONTADOR` · `CAD.DOMINIO_CONTADOR` · `CAD.REUSO_NO_MAPA` ·
`CAD.REUSO_POR_LOGRADOURO` · `CAD.REUSO_POR_CEP` · `CAD.N_EXTRACAO_BRUTA` ·
`CAD.CPF_REMOVIDOS`

Ajudantes: `CAD.milhar(n)` → "37.356" · `CAD.pct(n)` → "98,9%" ·
`CAD.pct(n, total)` para outro denominador.

Parágrafos prontos — **prefira-os a reescrever a explicação**:
`CAD.paragrafo_tipo_porte()` · `CAD.paragrafo_academia()` · `CAD.paragrafo_cpf()` ·
`CAD.paragrafo_email_contador()` · `CAD.paragrafo_geocodificacao_reuso()`

Os parágrafos vêm com `<b>` de reportlab. Em Markdown (README), troque por `**`.

## Outras afirmações que ficaram falsas

| Frase | Onde | Por quê |
|---|---|---|
| "surge um desequilíbrio estrutural importante" | análise estratégica, documento completo (§6.4) | a tabela que ela introduz mostra Reciclagem 38,4% e **Reuso 37,0%** — empatados. Era verdade quando Reuso tinha 58.647. Hoje descreve o contrário do que a tabela mostra |
| "das 6 categorias da ISO 59000, a base alcança 3" | documento completo (~L446) | o próprio documento lista **6** categorias com contagem na tabela §6.4 (Reciclagem, Reuso, Logística reversa, Remanufatura, Valorização energética, Bioeconomia). Contradiz a si mesmo três vezes |
| "engrossariam em quase metade a página" | README (~L71) | medido: **+25,3%** |
| docstring que diz não haver cifra à mão | `gerar_redirecionamentos.py` | as linhas 18-19 ainda carregam 8.958 e 24.171 escritos à mão |

## O que NÃO é defeito — não "conserte"

- **"cinco grupos"** na legenda da figura do relatório de entrega: a legenda já
  diz explicitamente "o tema como era até 29/11/2026, antes do corte… hoje o tema
  se chama Reuso e tem um grupo só". Está correto. **Deixe como está.**
- **"Reuso e reparo"** no título "Corte de 29/11/2026 — a camada 'Reuso e reparo'
  passou a ser 'Reuso'": é o nome histórico, datado. Correto.
- **"58.647"** e **"oficinas de conserto"** dentro de
  `AMP.paragrafo_corte_reparo()`: descrevem o estado anterior, datado. Corretos.

## Regra de ferro do projeto

**Se um número aparece num documento gerado, ele sai de uma função que o apura,
nunca de um literal.** Já está no README; estes arquivos a violavam.

## Como validar

```bash
cd /Users/helan/Documents/Claudinho/projetos/senac
.venv/bin/python <seu_gerador>.py
```

Tem de rodar sem erro. Depois confira no texto gerado que não sobrou nenhum de:
`83.338` (fora do contexto de limpeza de CPF), `92,7%`, `99,5%`, `83,8%`,
`553`, `1 resultado`, `0,4% do universo`, `66 organiza`, `356 cooperativas`.

**NÃO** edite `cadastro_numeros.py`, `ampliacao_numeros.py`, `cnaes_circulares.py`,
`dados_app.py` nem `gerar_app.py` — estão prontos.
