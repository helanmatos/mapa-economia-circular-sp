# Mapa de Economia Circular — Estado de SP

Mapeamento georreferenciado de iniciativas de economia circular no estado de São Paulo, construído para o projeto **Revolução Circular** (SENAC SP, Geração 2027).

**[Abrir o mapa](https://helanmatos.github.io/mapa-economia-circular-sp/)** — aplicação única com cinco temas: Hub Circular, Tratamento de resíduos, Ciclo biológico, Reuso e Contexto do município.

## O que tem no mapa

- **15.365 estabelecimentos** de resíduos sólidos urbanos (matrizes e filiais, de 14.972 empresas distintas) (coleta, tratamento, recuperação de materiais), extraídas dos Dados Abertos do CNPJ da Receita Federal e geocodificadas em duas passadas — Nominatim/OpenStreetMap e, para o que ele não achou, coordenada do CEP validada contra o polígono do município.
- **239 usinas de energia** por biogás/biomassa em operação, via dados abertos da ANEEL (SIGA), já com coordenadas oficiais.
- Filtro por **Região Administrativa** (as 16 RAs do estado) nos temas de pontos, e **coloração por categoria circular** no tema de tratamento — as categorias da ISO 59000 presentes na base (Reciclagem, Bioeconomia, Valorização energética e, desde a correção de 21/11/2026, Remanufatura e Logística reversa — Reuso tem tema próprio) mais o balde não-circular de Tratamento/disposição. Categoria é modo de cor, não filtro.
- **Cinco temas numa aplicação só** (`index.html`), com troca instantânea entre eles — os dados são carregados uma vez e o que muda é filtro, cor e visibilidade, então nada recarrega. Sair do Hub reenquadra o mapa (na RA filtrada, ou no estado inteiro); voltar ao Hub retoma o drill-down onde estava. O reenquadramento é proposital: herdar o enquadramento anterior deixava o estado minúsculo num canto.

### Hub Circular — índice de maturidade

Reformulação proposta em reunião de produto (07/09/2026): em vez de olhar empresa por empresa, o Hub Circular mede quantos dos 4 elementos de infraestrutura existem em cada lugar — Coleta, Reciclagem, Tratamento/Disposição e Orgânicos (compostagem + energia).

O **nível do município** é a contagem direta desses 4 elementos. Dos 645 municípios: 64 no nível 0, 135 no nível 1, 220 no nível 2, 170 no nível 3 e 56 no nível 4 — média estadual de 2,03 serviços por município.

A **classe da Região Administrativa** é a média dos municípios dela, arredondada, sujeita a uma **trava de lacuna**: quanto maior a fatia de municípios sem nenhum registro, mais baixo o teto da classe (a partir de 15% o teto é 2, de 30% é 1, de 50% é 0). A trava só rebaixa, nunca promove. Vale registrar que, **com os dados atuais, a trava não chega a ser acionada em nenhuma das 16 RAs** — ela é uma salvaguarda contra uma região com média alta concentrada em poucos municípios, situação que hoje não ocorre. O que efetivamente corrige a leitura é a troca da presença regional pela média municipal.

Uma **hachura diagonal** sobre o polígono mostra a fatia de municípios sem registro — um segundo canal, independente da cor, e o único que sobrevive à impressão em preto-e-branco. Onze RAs saem lisas e cinco com hachura leve; com a base atual nenhuma chega à hachura forte.

Isso substituiu a regra anterior, que pintava a RA pela presença do serviço *em algum lugar da região*: bastava um município ter tratamento para a região inteira virar "circular completo", e 15 das 16 RAs apareciam no nível máximo — ou seja, a régua não separava quase nada. O caso mais claro era a 8ª São José do Rio Preto, pintada do mesmo verde-escuro que a 1ª Grande SP e a 2ª Santos tendo 21,9% dos seus municípios sem nenhum registro, contra zero nas outras duas.

### Duas escalas, cada uma no nível em que funciona

O índice tem duas leituras, e a escala **acompanha o nível de navegação** — não é preferência, é o que os dados sustentam:

| Nível | Escala | Por quê |
|---|---|---|
| **Estado** (16 regiões) | Média municipal, 0-4 | É a única que não deixa uma região verde tendo um quinto dos municípios vazio |
| **Município** | Escada nomeada (básico / estruturado / circular) | Sem agregação, presença *é* a realidade local — e o nome comunica melhor que "2 de 4" |

A **escada composicional** é a leitura proposta na reunião: não conta quantos serviços existem, verifica *quais*. Básico = coleta + reciclagem; estruturado = + tratamento; circular = + orgânicos. Aplicada aos 645 municípios: 56 circulares (8,7%), 65 estruturados (10,1%), 294 básicos (45,6%), **166 incipientes (25,7%)** e 64 sem nada (9,9%). Os "incipientes" têm algum serviço mas não fecham nem coleta + reciclagem — um quarto do estado, que a contagem simples misturava com quem tem a base montada.

**Por que a escada não serve para a região.** Agregada por RA, ela volta a medir "presença em algum ponto do território" — exatamente o defeito que a média veio corrigir. Pela escada, 15 das 16 regiões são "circulares" — ou seja, ela praticamente não separa nada nesse nível. Entre as 15 está a 9ª Araçatuba, que tem **um único** estabelecimento de tratamento e 23,3% dos municípios sem nenhum registro. A única exceção é a 16ª Itapeva, e só porque não tem nenhum estabelecimento de tratamento. Abrir Araçatuba no mapa mostra o problema de imediato: a região verde se desfaz em 10 municípios sem nada, 14 incipientes, 18 básicos e **um** circular.

**Por que a escada é melhor no município.** Ela prioriza o tratamento/disposição, que é o elo escasso do estado — 326 estabelecimentos, contra 6.107 de coleta e 8.834 de triagem. As duas escalas discordam em 134 dos 645 municípios — a contagem chama de "quase completo" municípios que a escada mantém em "básico" por falta de tratamento, e chama de "intermediário" outros 29 que a escada rebaixa a "incipiente" porque não fecham coleta + reciclagem (16 só sem coleta, 12 só sem reciclagem, 1 sem as duas). Os 2 restantes são municípios de nível 3 que a escada também rebaixa a "incipiente".

O botão de escala continua no painel para comparar as duas; ao mudar de nível ele volta ao padrão. Forçar a escada no estado exibe um aviso explicando o que aquela leitura esconde.

Com a regra atual nenhuma RA alcança a classe 4. Quatro chegam à classe 3 (1ª Grande SP, 2ª Santos, 5ª Campinas e 6ª Ribeirão Preto), onze ficam na classe 2 e apenas a 16ª Itapeva fica na classe 1. Coleta e reciclagem são universais na leitura antiga, por região — as 16 RAs têm as duas em algum ponto do território. Na leitura que a régua atual usa, a municipal, não são: 488 dos 645 municípios têm coleta (75,7%), 492 têm reciclagem (76,3%) e só 415 têm as duas (64,3%). Tratamento/disposição é mais escasso ainda — 130 municípios (20,2%) — e é ele, somado ao tamanho do vazio interno, que mais separa as regiões.

## Os cinco temas

**1. Hub Circular** — as 16 Regiões Administrativas coloridas por maturidade, com drill-down: clica na região e ela abre nos municípios, clica no município e aparecem os pinos de cada empresa. A escala acompanha o nível: **média municipal no estado, escada nomeada no município** (ver a seção acima). O botão permite comparar as duas.

**2. Tratamento de resíduos** — as 7 camadas da cadeia (coleta e movimentação, triagem e recuperação, logística reversa, remanufatura, orgânicos, tratamento e disposição, descontaminação), **combináveis entre si**: dá para ver coleta e triagem juntas, ou isolar só descontaminação. Alterna entre colorir por **camada da cadeia**, **categoria circular (ISO 59000)**, **tipo de organização** ou **porte da empresa**. As seis categorias da ISO têm contagem real desde 21/11/2026: versões anteriores mostravam reuso, remanufatura e logística reversa com zero, afirmando que não teriam CNAE próprio na Receita Federal — têm, e o que havia era um recorte de 10 códigos restrito à cadeia de resíduo sólido. Dentro de "triagem e recuperação" há a sub-camada de material recuperado — metal, plástico e um terceiro balde honesto. Só metal e plástico têm CNAE próprio na Receita Federal; papel, vidro e construção civil caem todos no genérico 3839-4/99 e não podem ser separados por esta fonte.

**3. Ciclo biológico** — compostagem, biogás e biomassa energética, com o **raio do círculo crescendo com a potência outorgada até 100 MW** (acima disso ele satura, senão uma usina de 300 MW apagaria o resto do mapa). São 343 unidades — 104 usinas de compostagem, 13 de biogás e 226 de biomassa — somando 6.951,3 MW, quase tudo bagaço de cana no cinturão canavieiro. O contraste com o tema 1 é o achado: resíduos sólidos se concentram na Grande SP, energia se concentra no interior agrícola.

**4. Contexto socioeconômico** — população (IBGE) e IDHM (Ipeadata / Atlas do Desenvolvimento Humano) nos 645 municípios, cruzados com o índice de maturidade. É o cruzamento pedido na reunião, e ele **qualifica a hipótese original**: a intuição era que o vazio circular acompanharia o IDH baixo. Acompanha, mas fracamente — a correlação com o IDHM é 0,44, enquanto a correlação com o **tamanho da população** é 0,69 — medida sobre o *logaritmo* da população, porque ela é assimétrica demais (metade dos municípios tem menos de 13 mil habitantes e a capital tem 11,9 milhões); sobre o valor bruto ela cai para 0,17, que mede a assimetria e não a relação. A população mediana salta de 3.689 habitantes nos municípios sem nenhum serviço para 109.644 nos que têm os quatro (fator de 30×), enquanto o IDHM médio mal se move (0,720 contra 0,767).

O que isso muda: se o determinante fosse renda, a resposta seria política de desenvolvimento regional. Como é **escala**, a resposta é arranjo intermunicipal — um município de 4 mil habitantes não sustenta aterro licenciado nem usina de triagem por mais rico que seja. Somado ao achado de que o vazio está *dentro* das regiões e não entre elas, isso aponta para consórcio, transbordo e escala compartilhada.

O IDHM municipal é de **2010** — não por escolha de fonte, mas porque é o mais recente que existe: depois do Censo 2010 o índice passou a ser calculado com a PNAD Contínua, que só tem representatividade estadual, e a versão com o Censo 2022 ainda não saiu. O app declara a defasagem na própria legenda.

Desde novembro de 2026 o tema 4 traz também as **cinco variáveis de resíduos** que só ficaram disponíveis depois do período eleitoral, no mesmo seletor: **massa de RSU** e **qualidade do aterro (IQR)** pela CETESB, **cobertura de coleta seletiva** e **recuperação de material** pelo SINISA, e **organizações de catadores** pelo SINIR — estas últimas também como pontos no mapa, com o raio proporcional ao número de associados e popup com materiais, beneficiamento e participação em logística reversa.

O contraste entre as duas metades do seletor é o novo achado: a base de CNPJ mostra onde existe *empresa*, a CETESB e o SINISA mostram o que o *município* faz. São coisas diferentes — há município com empresa de reciclagem e cobertura de coleta seletiva zero, e vice-versa. A recuperação mediana do estado é de **0,5% do resíduo coletado** (média 2,8%), e **337 dos 645 municípios, 52,2%, dispõem o resíduo fora do próprio território**: o problema de escala apontado pelo cruzamento com população aparece aqui de novo, agora medido em tonelada.

Em 21/11/2026 entraram no mesmo seletor duas camadas pedidas no item 9 do escopo: **densidade populacional**, calculada da própria malha do IBGE (`area_municipios.py`), e **polos industriais** — pessoal ocupado na indústria de transformação por município, do Cadastro Central de Empresas do IBGE (CEMPRE 2024): 2.722.640 postos em 174.121 unidades locais no estado.

A escolha de medir indústria por *emprego* e não por contagem de CNPJ é deliberada: contar estabelecimentos pesaria uma metalúrgica de 3 mil funcionários igual a um MEI. **24 municípios aparecem em cinza por sigilo estatístico** — o IBGE suprime o número quando poucas empresas no município permitiriam identificá-las. Sigilo não é ausência de indústria, e o mapa diz isso no popup em vez de pintar zero.

É a camada para ler contra a infraestrutura circular: onde há indústria há geração de resíduo em escala e demanda potencial por material recuperado.

Os temas 2, 3 e 5 têm ainda filtro por Região Administrativa e alternância entre pontos e mapa de densidade.

**5. Reuso** — 14.211 pontos de comércio de usados e de peças recuperadas (varejo de artigos usados e de peças de veículos e motos), em 434 municípios, hoje num **grupo só**: "Comércio de usados e peças recuperadas". É o tema que entrou na correção de 21/11/2026, e **vive em arquivo separado**: os pontos ficam em `pontos_ampliacao.json` e só são baixados quando alguém abre o tema. Inline, eles engrossariam a página de todo mundo em **25,3%**, incluindo quem nunca abre esse tema. O arquivo não é GeoJSON: guarda os pontos em colunas, com dicionário para os valores que se repetem (ver `compacta_pontos.py`) — são 2,1 MB em vez de 5,5, e o tema abre bem abaixo dos 0,3 s medidos quando ele ainda pesava 8,2 MB. Para uso em SIG, o arquivo correspondente é `empresas_sp_ampliacao_enriquecido.csv`, com latitude e longitude.

> ⚠️ **`pontos_ampliacao.json` tem de ser publicado junto com o `index.html`, na mesma pasta.** Sem ele o tema abre vazio, com um aviso de arquivo ausente. Abrir o `index.html` direto do disco (`file://`) também não funciona para este tema: o navegador bloqueia a leitura do arquivo ao lado. Para testar localmente, sirva a pasta (`python3 -m http.server`) e acesse por `localhost`.

> **A divisão 95 do CNAE — reparação de objetos pessoais e domésticos — saiu do recorte em 29/11/2026**, por decisão de escopo, e com ela o tema deixou de se chamar "Reuso e reparo". Eram **44.436 estabelecimentos, 75,8% da camada**, que tinha 58.647 pontos até aquela data; sobraram os 14.211 de comércio de usados. O documento de escopo do cliente foi medido palavra por palavra: "reuso" aparece cinco vezes, inclusive na lista de categorias sugeridas e no pedido de "% por tipo"; reparo, reparação, conserto, manutenção, oficina e usado não aparecem nenhuma vez. Tecnicamente a inclusão se sustentava — reparar é **R4 no esquema dos 9R** —, então a exclusão é de **escopo, não de dado**, e é reversível em duas linhas: ver `REPARO_FORA` em `cnaes_circulares.py`, que traz a medição e o caminho de volta.

> **O custo do corte fica registrado, não escondido**: dos 44.436 que saíram em 29/11/2026, 29.554 — dois terços — eram o setor Eletroeletrônicos da PNRS, nos CNAEs `9512-6/00` e `9521-5/00`. Com a saída, nenhum CNAE do mapa carrega mais esse rótulo de setor, e é por isso que os setores da PNRS recuperados pela ampliação passaram a ser **pneus e baterias**. A *categoria* Logística reversa não foi afetada: ela tem CNAEs próprios de atacado de sucata.

> **Precedente do corte maior**: reparação de bicicletas (`9529-1/04`) já havia saído do recorte em 26/11/2026, pelo mesmo motivo e com o mesmo desenho — eram 1.728 estabelecimentos em 351 municípios, a inclusão também se sustentava tecnicamente (R4 reparo), o CNAE foi para a lista de excluídos em `cnaes_circulares.py` com o caminho de volta documentado e o ícone de bicicleta continua definido. Três dias depois o mesmo critério de escopo foi aplicado à divisão 95 inteira.

Recolocar um produto em circulação é a estratégia **Reuso**, uma das seis categorias da ISO 59000 que o escopo pede — e, desde 29/11/2026, é a única ponta dessa estratégia que o mapa cobre. Estes estabelecimentos **não entram no índice de maturidade**, que mede especificamente a infraestrutura de resíduo sólido — um ferro-velho é economia circular, mas não é coleta nem reciclagem.

### Pictograma por tipo de atividade

Cada ponto do mapa abre com um pictograma do que a iniciativa faz — caminhão para coleta, funil para triagem, meia-volta para logística reversa, etiqueta de preço para comércio de usados, e assim por diante. Há **um ícone para cada tipo de atividade** — 11 ao todo (7 camadas da cadeia, 3 do ciclo biológico, 1 grupo de reuso) —, na mesma cor que a categoria tem na legenda e no ponto, e eles aparecem também nas listas de camadas: um pictograma que só existe no popup é decoração, porque ninguém aprendeu o que ele significa. O arquivo define 16: os cinco que sobram — quatro dos grupos de reparo da divisão 95 e o de bicicleta — continuam lá, sem tipo correspondente no mapa, para o caso de as decisões de escopo de 26 e 29/11/2026 serem revistas.

Custam **2,9 KB no total**: são declarados uma vez como `<symbol>` e reaproveitados por `<use>`, então os 38,4 mil pontos custam o mesmo que um. `icones.py` aborta se alguma categoria ficar sem ícone — sem isso, uma camada nova renderizaria um disco vazio, que não dá erro e só fica errado em silêncio.

**Por que não o logo real da empresa.** A alternativa foi medida em 21/11/2026 e descartada. A base não tem site nem logo; a única ponte seria o domínio do e-mail, e o funil é brutal: dos 84.194 pontos de então, 94% tinham e-mail, mas só 13% têm domínio próprio e 6% têm domínio exclusivo da empresa. Depois de excluir contabilidades e microempresas, sobram 1.322; destes, 70% têm site no ar, 52% servem um ícone e **57% do domínio realmente pertence à empresa**. O resultado seriam cerca de 300 pins com logo — 0,4% do mapa — com **um em cada três mostrando a empresa errada**.

A causa é estrutural: o e-mail do MEI quase nunca é dele, é do contador. O domínio `maismei.com.br` sozinho aparece em **219 dos 38.167 estabelecimentos** da base. Filtrar por domínio exclusivo não resolve, porque o contador com um cliente só passa pelo filtro — na amostra apareceram `grupoatual.com.br` para a CISA Agronegócios, `dgr.com.br` para a VCPAV e `lawini.com.br` para a SAGA. Logo errado no pin de uma empresa é erro de dado, não detalhe estético.

## Fontes de dados

| Fonte | Uso | Cobertura |
|---|---|---|
| Receita Federal (CNPJ) | Empresas de resíduos por CNAE | Ativa, set/2026 |
| ANEEL (SIGA) | Usinas de biogás/biomassa | Operação, jul/2026 |
| IBGE/Wikipédia | Município → Região Administrativa | 645 municípios |
| IBGE (API de agregados) | População municipal | Estimativa 2026 + Censo 2022, 645/645 |
| Ipeadata (base do Atlas do Desenvolvimento Humano) | IDHM e dimensões | Censo 2010, 645/645 |
| CETESB — Inventário Estadual de RSU | Massa de resíduo (t/dia), IQR do aterro, destino | Edição 2025 (publicada 04/11/2026), 645/645 |
| SINISA (Ministério das Cidades, sucessor do SNIS) | Coleta, coleta seletiva, recuperação de material | Ano-base 2024, 645/645 municípios listados, 616 responderam |
| SINIR (MMA) | Organizações de catadoras e catadores | Cadastro de 11/2026, 212 organizações em 110 municípios |

As três últimas estavam indisponíveis durante o defeso eleitoral e foram incorporadas em 20/11/2026. O casamento com a malha é sempre por **código IBGE**, nunca por nome: o SINISA grafa "Aparecida D Oeste" onde o IBGE usa apóstrofo e escreve Florínia onde o IBGE registra Florínea — oito municípios se perdiam no join por nome.

A extração da CETESB é validada a cada execução contra o total que o próprio inventário declara (41.083,03 t/dia): a soma dos 645 municípios fecha em 41.017,31 t/dia, **−0,16%**. A validação existe porque duas tentativas anteriores de parsear o PDF fecharam 20% acima do oficial, puxando valores de um anexo vizinho (IQT, de transbordo) cujas colunas são quase iguais.

## Documentos

- [`documento_completo_mapa_economia_circular.pdf`](documento_completo_mapa_economia_circular.pdf) — documento técnico completo: processo, fontes de dados, método, qualidade/limitações, conteúdo dos mapas, insights, conclusões e o que falta dentro do escopo formal.
- [`analise_estrategica_mapa_economia_circular.pdf`](analise_estrategica_mapa_economia_circular.pdf) — análise estratégica: concentração regional, "desertos circulares", lacunas na cadeia circular e KPIs.
- [`relatorio_entrega_mapa_economia_circular.pdf`](relatorio_entrega_mapa_economia_circular.pdf) — relatório de entrega ao cliente, com as capturas de tela do app.
- [`guia_de_acesso_mapa_economia_circular.pdf`](guia_de_acesso_mapa_economia_circular.pdf) — guia de acesso: qual link abrir, por que há mais de um, e como os dados foram captados e organizados. Feito para o evento, onde a pergunta chega de pé.
- [`relatorio_mapa_economia_circular.pdf`](relatorio_mapa_economia_circular.pdf) — **não é mais o relatório da primeira entrega.** Desde 29/11/2026 é um aviso de uma página que manda o leitor para os documentos atuais (ver abaixo). O original está no histórico: `git show 02634dd:relatorio_mapa_economia_circular.pdf > original.pdf`.

### Os quatro endereços da primeira entrega

`mapa_calor.html`, `mapa_economia_circular.html`, `mapa_hub_circular.html` e `relatorio_mapa_economia_circular.pdf` eram páginas próprias da entrega de julho/2026, congeladas numa base de **8.958** estabelecimentos contra os **24.171** que o mapa de hoje mostra no mesmo escopo (mais **14.211** de reuso numa camada que vem desligada — o aviso compara com 24.171 porque é o que o visitante encontra na tela ao cair no mapa). Não foram apagadas porque os links circularam em e-mail e apresentação — e um deles está citado no documento de escopo do cliente. Em 29/11/2026 `gerar_redirecionamentos.py` passou a sobrescrevê-las: os três HTML redirecionam para o equivalente atual (`?tema=`/`?modo=`, ver o bloco "vista por URL" em `gerar_app.py`) e o PDF, que não pode redirecionar, virou aviso de uma página. **Não rodar `gerar_mapa.py`, `gerar_mapa_calor.py`, `gerar_mapa_hub_circular.py` nem `gerar_relatorio.py`**: eles ressuscitariam as páginas velhas sobre a base de hoje.

## A base de empresas estava 32% incompleta — e por quê

A primeira entrega publicou **10.509 estabelecimentos**. A base correta tem **15.371**: faltava um terço, e a falta não era aleatória.

A causa é uma linha de código. O leitor de CSV do DuckDB rodava com `ignore_errors=true`, que descarta a linha malformada **sem avisar**. Medido sobre o mesmo arquivo (parte 3 da edição de 14/06/2026, 4.753.435 linhas):

| Leitor | Linhas lidas | Estabelecimentos filtrados |
|---|---|---|
| `ignore_errors=true` | 2.926.603 — descarta 1.826.832 (38,4%) em silêncio | **966** |
| `store_rejects=true` | 4.752.980 — registra 473 rejeições reais | **1.367** |
| Parser Python com aspas | todas | **1.367** |

O mecanismo: uma aspa não fechada num campo de texto livre desalinha o parser, e `ignore_errors` joga fora o bloco inteiro até ele reencontrar o ritmo — cerca de 3.900 linhas por ocorrência. Como cadastro antigo tem mais lixo nesses campos, **a perda saiu enviesada por idade**: 87–94% de captura para registros abertos de 2022 em diante, 21–33% para os anteriores a 2018. A perda **não** era geográfica (a captura ia de 64,6% na 6ª Ribeirão Preto a 73,4% na 2ª Santos, contra 68,4% no estado), nem por tamanho de município, nem por IDHM — por isso o ranking de desertos (mesmo trio: Itapeva, Registro, Araçatuba) e o achado de "escala, não renda" sobreviveram. Mas não foi só valor absoluto que mudou: **7 das 16 RAs trocaram de classe** — a classe 3 passou de uma região para quatro e a classe 1 caiu de cinco para uma — e duas RAs saíram da hachura forte, porque o vazio interno delas encolheu (São José do Rio Preto de 31,2% para 21,9%, Araçatuba de 32,6% para 23,3%).

O `extrai.py` agora usa `store_rejects=true` e o experimento está documentado no próprio código. O filtro de UF/CNAE também deixou de usar `awk -F';'`, que não é parser de CSV e perdia 1,98% dos registros (208 na base de junho) por causa de `;` dentro de campo entre aspas — o awk do macOS não tem `FPAT`.

A troca de base é de 14/06/2026 para **14/09/2026**, e foi validada contra fonte independente (consulta pública de CNPJ) em duas direções: dos 836 estabelecimentos que saíram, uma amostra de 15 confirmou 13 BAIXADA/INAPTA e 2 com CNAE trocado; dos 5.698 que entraram, 15 de 15 são ATIVA, com CNAE de resíduo, em SP. Os 8% de saída em três meses se explicam por uma varredura de inaptidão da Receita.

## Geocodificação em duas passadas

**15.365 dos 15.371 estabelecimentos (100,0%) estão no mapa.** Chegar aí exigiu duas passadas, porque a primeira tinha um vazio grande e enviesado.

**1ª passada — Nominatim/OpenStreetMap.** Geocodificou 12.774 (83,1%). A **taxa** de falha era maior no interior — 26,8% na 16ª Itapeva e 25,0% na 7ª Bauru e na 11ª Marília, contra 13,0% na 1ª Grande SP —, o que o OSM explica: ele mapeia mal rua de cidade pequena. Mas o **volume** é metropolitano: 796 dos 2.597 (30,7%) estão na própria Grande SP e 237 só na capital, o município que mais falhou em número absoluto. E a correlação entre falhar e ser região vazia é só moderada (r≈0,49): a 13ª Barretos, sem nenhum município vazio, falhou 22,7%, e a 2Aª Registro, um dos três desertos, foi a que menos falhou (2,8%). Ou seja: a falha penalizava o interior na proporção, não no total, e não era um espelho do vazio.

**2ª passada — por CEP.** Todos os 2.597 têm CEP de 8 dígitos (2.237 distintos), e o CEP tem coordenada em bases que não dependem do OSM. A escolha da fonte saiu de um teste prévio, **numa amostra de 60 CEPs reais da base**:

| Fonte | Retorna coordenada | Cai no município certo |
|---|---|---|
| **BrasilAPI v2** | 97% | **100% das que retorna** |
| AwesomeAPI | 100% | 92% — 8% caem na Grande SP |
| ViaCEP | — | não devolve coordenada |
| Photon (OSM) | sim | erra o município |

A BrasilAPI entrou como fonte principal e a AwesomeAPI como reserva. **Toda coordenada é validada contra o polígono do município declarado no CNPJ.**

Na execução completa os números da amostra não se repetiram exatamente — e a surpresa foi de onde veio o erro. A BrasilAPI respondeu 2.325 dos 2.337 CEPs consultados (99,5%), mas **4 dessas respostas caíram fora do município**: para quatro CEPs de Pedreira ela devolveu sempre o mesmo ponto, −23,70675 / −46,64982, dentro de São Paulo, a cerca de 110 km do município declarado. A AwesomeAPI respondeu 12 e errou 1 (Nhandeara, com ponto em Guaratinguetá). Por taxa a reserva continua pior (91,7% contra 99,8%), mas **5 dos 6 descartes vieram da fonte principal** — a validação não existe para proteger da reserva, existe para proteger das duas.

Resultado: **2.591 dos 2.597 recuperados**, 6 descartados por cair fora do município. Empresas sem coordenada caíram de 2.597 para **6**, municípios sem nenhum ponto no mapa de 33 para **zero**, e a pior taxa de falha por região de 26,8% para **0,17%**.

**O índice não mudou com isso** — [64, 135, 220, 170, 56], média 2,03 — e isso é o esperado: desde a v7 o índice é calculado por município, e o município sempre esteve preenchido em 100% dos registros. A geocodificação corrigiu o **mapa**, não a medida.

**Ressalva de precisão:** os 3.653 pontos vindos de CEP (1.062 da 1ª passada + 2.591 da 2ª) **não têm precisão de rua**. Até 26/11/2026 este README dizia que tinham precisão de logradouro; a medição daquele dia desmentiu: a BrasilAPI devolve o **centro do município** para quase todo CEP — 45.264 CEPs consultados caem em 880 coordenadas, e os 12.025 CEPs da capital devolvem todos a Praça da Sé. A validação original não pegava isso porque só conferia se o ponto caía *dentro* do município, o que um centroide sempre satisfaz. O popup marca esses pontos como aproximados, e o índice não é afetado: ele é calculado por município, que vem do CNPJ.

## Limitações conhecidas

**Correção de 21/11/2026.** Este README afirmava que reuso, remanufatura e logística reversa não têm CNAE próprio na Receita Federal. Têm. A afirmação foi conferida contra a tabela oficial de CNAEs e o que havia era um recorte de 10 códigos que cobria apenas a cadeia de resíduo sólido — uma das seis categorias da ISO 59000. Ampliada a lista para **20 CNAEs**, as três somam hoje **22.796 estabelecimentos** em São Paulo: 14.224 de reuso, 6.149 de logística reversa e 2.423 de remanufatura — mais dois setores que a PNRS nomeia e o recorte antigo não alcançava (pneus e baterias). A lista chegou a 28 códigos e as três categorias a 68.984 estabelecimentos; depois disso dois cortes de **escopo** as reduziram, reparação de bicicletas em 26/11/2026 e a divisão 95 do CNAE em 29/11/2026 (ver o tema 5, onde o custo de cada um está registrado). Logística reversa e remanufatura entraram no mapa principal; reuso ficou em tema próprio, desligado por padrão. Nenhum dos dois entra no índice de maturidade, que mede a cadeia de resíduo sólido. O SINIR acrescenta o que dá para saber de logística reversa hoje: **131 das 212 organizações declaram participar** e **117 declaram comercializar crédito**, mas isso é participação declarada por organização, não o fluxo de material, que o módulo de logística reversa do MMA ainda não publica.

**Tipo e porte entraram; academia não.** O item 5 do escopo pede classificar as iniciativas por tipo (pública, privada, ONG, academia) e escala. Tipo e escala agora saem do arquivo EMPRESAS da Receita Federal: natureza jurídica dá o tipo, porte e capital social dão a escala. Cruzados os dois, o resultado é um achado em si: **98,9% são empresas privadas e 87,5% são microempresas**, com 75,3% declarando capital social de até R$ 50 mil. A economia circular formal de São Paulo é micro e privada, não uma rede de cooperativas nem de programas públicos: as cooperativas existem (355, forma jurídica da maioria das organizações de catadores), mas são 1,0% do universo formal; o terceiro setor são 64 organizações e o poder público, 7. Os percentuais são do **recorte vigente — 37.356 empresas, 38.167 estabelecimentos** —, apurados por `cadastro_numeros.py`. Até 30/11/2026 este trecho publicava o perfil da **extração inteira** da Receita, bem maior que o recorte, como se fosse o da base do mapa.

**Academia é efetivamente zero, e isso é limitação de fonte, não achado.** A natureza jurídica não tem código para "universidade" — a USP é autarquia estadual, a Unesp e a Unicamp são fundações públicas, os mesmos códigos de qualquer órgão. Buscar por razão social nas **37.356 empresas da base não encontra nenhuma**. O único achado anterior era uma empresa de CNAE 9529105 — da divisão 95, que saiu do recorte —, e já era falso positivo, de restauro: com ela fora, não resta nem o falso positivo. A mudança **reforça** a conclusão em vez de enfraquecê-la, porque antes era "um achado, e falso" e hoje é "nenhum achado". O motivo é simples: universidade não se cadastra com CNAE de resíduo nem de comércio de usados. Mapear academia exige outra fonte — o Diretório de Grupos de Pesquisa do CNPq, por exemplo.

**"Escala" não é alcance.** O escopo pede piloto / regional / estadual, que é alcance de iniciativa. O cadastro tem tamanho de empresa, que é outra coisa: microempresa não é sinônimo de piloto. O mapa mostra porte, que é dado oficial, e não inventa um alcance que a fonte não sustenta.

**CPF removido da razão social.** O MEI não tem nome empresarial: a Receita monta a razão social juntando o nome da pessoa ao seu CPF. A limpeza roda na origem (`tipo_organizacao.razao_social_publica`), sobre a **extração inteira da Receita e antes de qualquer recorte**: **17.285 das 83.338 empresas extraídas em 14/09/2026 (20,7%)** tinham CPF embutido. Os 83.338 são o tamanho dessa extração, **não o da base do mapa** — e a conta não é recontável sobre o recorte vigente, porque o arquivo bruto de EMPRESAS da Receita não fica versionado no repositório. Como o mapa é público e os CSVs são versionados, o CPF sairia nas duas pontas; por isso ele é removido antes de ser gravado em qualquer arquivo derivado, e `monta_cadastro.py` aborta se algum escapar. Nada de valor analítico se perde: o estabelecimento continua identificado pelo CNPJ, que é dado público de pessoa jurídica.

As fontes novas são de três naturezas diferentes, e isso limita o que cada uma sustenta:

- **CETESB é fiscalização** (a CETESB vai ao aterro e dá a nota): é o dado mais firme dos três. Dez municípios ficam sem nota de IQR em 2025. Sete deles porque dispõem fora de São Paulo — em MS, MG, RJ e SC —, e a CETESB só avalia aterro paulista; os outros três (Buritizal, Ituverava e Embu das Artes) dispõem dentro do estado, por outro motivo.
- **SINISA é declaração do município**, e erra. Em **139 municípios (21,6%)** a massa per capita declarada divergiu mais de 2× da medida pela CETESB — São José dos Campos declarou 12,43 kg/hab.dia contra 1,09 medido, mais de 11×. A coleta seletiva e a recuperação devem ser lidas como *o que o município diz*, não como medida.
- **O indicador de "disposição final inadequada" do SINISA não é usado no mapa.** Em **33 municípios** ele marca 50% ou mais de disposição inadequada enquanto a CETESB dá ao mesmo aterro nota 8,0 ou mais. A hipótese de que fossem municípios que dispõem fora do território foi testada e **não explica** (70% deles dispõem fora, contra 57% do grupo de controle — diferença pequena demais). Sem explicação identificada, o indicador fica fora da visualização.
- **A composição por material do SINISA** (papel, plástico, metal, vidro) tem só **14% de preenchimento** e não serve como camada municipal.
- **SINIR é declaração da própria organização.** Em **12 das 212** a massa declarada é implausível — uma cooperativa de 23 associados declara 80.000 t/mês, que seria 6,5% de todo o resíduo do estado. São declarações em quilo informadas como tonelada. Essas 12 ficam marcadas no CSV e o popup não mostra o número. Somando só as 200 plausíveis, as cooperativas recebem **24.750 t/mês**, equivalente a 2,0% do RSU estadual — coerente com a recuperação de 2,8% medida pelo SINISA, o que é a checagem que dá confiança no resto.
- Duas das 212 organizações têm coordenada fora do estado e não entram no mapa; 11 caem no estado mas fora do município declarado e o popup as marca como aproximadas.

A validação cruzada das três fontes está em [`valida_fontes.py`](valida_fontes.py) e sai em `validacao_fontes.csv`, uma linha por município com os sinais de alerta. Ela roda antes de qualquer número ir para o mapa ou para um documento, porque os quatro erros mais sérios deste projeto passaram justamente por falta disso: uma extração que descartava 32% dos estabelecimentos em silêncio, um join que falhou em silêncio, um viés de geocodificação na direção da conclusão e três documentos com três contagens diferentes.

## Reproduzindo o pipeline

Scripts em Python (DuckDB + reportlab), executados em sequência: `run_pipeline.sh` (extração CNPJ) → `geocodifica.py` (geocodificação Nominatim) → `extrai_aneel.py` (energia ANEEL) → `geocodifica_cep.py` (2ª passada por CEP) → `extrai_contexto.py` (população IBGE + IDHM Ipeadata) → `extrai_cetesb.py` (massa e IQR do Inventário da CETESB) → `extrai_sinisa.py` (indicadores de saneamento) → `extrai_sinir.py` (cooperativas de catadores) → `valida_fontes.py` (validação cruzada) → `monta_cadastro.py` (razão social, tipo de organização e porte, do arquivo EMPRESAS da Receita) → `extrai_industria.py` (pessoal ocupado na indústria por município, CEMPRE/IBGE) → `enriquece.py` (Região Administrativa + categoria circular + cadastro) → **ramo da ampliação**: `monta_ampliacao.py` (extrai os CNAEs da ampliação que seguem no recorte — 10, depois dos cortes de escopo de 26 e 29/11/2026) → `geocodifica_ampliacao.py coletar principal` e `juntar principal` (logística reversa e remanufatura, por endereço completo) → `geocodifica_ampliacao.py coletar reuso` e `juntar reuso` (reuso, por logradouro — 27 h de coleta sobre a extração inteira, antes dos cortes, respeitando 1 req/s do Nominatim) → `gerar_app.py` (a aplicação de cinco temas, que grava `index.html` **e** `pontos_ampliacao.json`) → `capturas_documento.py <porta>` (capturas de tela do app, com o `index.html` servido por `python3 -m http.server`) → `gerar_documento_completo.py` / `gerar_analise_estrategica.py` / `gerar_relatorio_entrega.py` / `gerar_relatorio_atualizacao.py` (os quatro PDFs regenerados). `gerar_guia_acesso.py` (guia de acesso) e `gerar_redirecionamentos.py` (as quatro páginas da primeira entrega, que passam a apontar para o mapa atual) fecham a sequência. `gerar_relatorio.py`, `gerar_mapa.py`, `gerar_mapa_calor.py` e `gerar_mapa_hub_circular.py` ficam de fora e **não devem ser executados**: são da primeira entrega, e rodá-los sobrescreveria os redirecionamentos com páginas geradas sobre a base de hoje.

### Onde ficam os dados brutos

Os CSVs derivados das fontes de resíduos são versionados — `cetesb_rsu_iqr.csv`, `sinisa_residuos.csv`, `sinisa_dicionario.csv`, `catadores_sp.csv` e `validacao_fontes.csv`, todos abaixo de 110 KB — porque é o que o app lê. Os **brutos ficam fora do git** (31 MB, em `dados_fontes/`, redistribuíveis a partir da origem):

| Arquivo | Origem |
|---|---|
| `inventario.pdf` + `inv.txt` | Inventário Estadual de Resíduos Sólidos Urbanos, CETESB (`inv.txt` é o texto extraído do PDF) |
| `SINISA_RESIDUOS_planilhas_2024/` | Planilhas do SINISA, Ministério das Cidades (`cidades.gov.br` — o host migrou de `app4.mdr.gov.br`) |
| `catadores.csv` | Cadastro de organizações de catadores do SINIR, MMA |

A base de CNPJ é atualizada por `atualiza_cnpj.sh <data>`, que baixa as dez partes de estabelecimentos da RFB e filtra cada uma **em streaming** — o arquivo descompactado nunca toca o disco, porque a parte 0 sozinha passaria de 20 GB de pico. Depois, `merge_cnpj.py <data>` monta o CSV e **mostra o diff contra a base em uso sem trocá-la**: a troca é decisão manual, porque muda o índice, o mapa e os três documentos regenerados de uma vez.

Quatro módulos concentram as regras para que mapa e documento nunca divirjam: **`maturidade.py`** (índice de maturidade, escalas de cor, escada composicional), **`dados_app.py`** (camadas, materiais e ciclos), **`ampliacao_numeros.py`** (os números da ampliação, contados do CSV sempre dentro do recorte vigente de CNAEs, com os parágrafos prontos que os PDFs interpolam) e **`cadastro_numeros.py`** (o perfil cadastral — tipo, porte, capital, academia, e-mail do contador —, apurado sobre o recorte vigente e não sobre a extração inteira). A regra é de ferro: **se um número aparece num documento gerado, ele sai de uma função que o apura, nunca de um literal.** Em 29/11/2026 ela foi cobrada na prática — os PDFs imprimiam 58.684 estabelecimentos de reuso enquanto o app mostrava 14.211, porque o módulo contava o CSV inteiro em vez de filtrar pelo recorte. Este README é a exceção consciente: é escrito à mão, e por isso os números dele têm de ser conferidos à mão contra esses quatro módulos a cada mudança de recorte — foi exatamente essa conferência que faltou até 30/11/2026, quando o perfil cadastral daqui vinha da extração inteira. O cruzamento de município entre fontes passa sempre por `enriquece.chave()` — normalizar só um lado do join faz ele falhar em silêncio, e foi assim que 105 usinas de energia ficaram fora do índice numa versão anterior.
