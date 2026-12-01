# Execução do brief 018 — Onda 5: TRF6, TRF5, TRF2 e Turmas Regionais de Uniformização

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7). Retomado depois dos briefs 027, 028 e 030, como o dono pediu. Este relatório substitui o relatório parcial da manhã (commit `b419096`).

**Resultado:**

| Tribunal | Súmulas | IRDR | IAC | Teses |
|---|---|---|---|---|
| **TRF6** | não encontradas | **2** (pelo número do processo) | **5** (numeração oficial, 1 salto) | — |
| **TRF5** | não encontradas | **33** (pelo número do processo; 1 repetido) | **3** (1 sem texto) | — |
| **TRF2** | **62** | **parada** (PDF com campos fora de ordem) | **parada** | — |
| **TRU2** | **65** (4 canceladas, 1 sem texto) | — | — | não encontradas |
| **TRU5** | não encontradas | — | — | **156** (pelo número do processo) |
| **TRU6** | não encontradas | — | — | **19** (1 suspensa) |
| TRU1 | `SEM_COLETA_AUTOMATICA` (site do TRF1, `robots.txt`) | | | |
| TRU3 | `SEM_COLETA_AUTOMATICA` (site do TRF3, sem resposta) | | | |
| TRU4 | `SEM_COLETA_AUTOMATICA` (página de súmulas proibida pelo `robots.txt` do TRF4) | | | |

- **Coletas:** a segunda coleta foi zerada em todas as fontes. Os textos conferidos por um segundo método são iguais (`textutil` para HTML, PDFKit para PDF).
- **Gate:** verde, com 358 testes.
- **Nível:** `CERTIFICADO_COM_RESSALVAS` em tudo o que foi coletado.
- **Banco depois do brief:** 8.844 enunciados, 8.750 versões, 11.129 eventos e 169 saltos.

| Commit | Conteúdo |
|---|---|
| `567bfe8` | TRF6, IRDR e IAC |
| `281345d` | TRF5, IRDR e IAC |
| `cd715c4` | súmulas do TRF2 e da TRU2 |
| `db411d5` | teses da TRU5 e da TRU6; fontes sem coleta em `certificacao.json` |

## Fase 1 — Levantamento

### Acesso

| Domínio | `robots.txt` | Observação |
|---|---|---|
| `portal.trf6.jus.br` | 200, sem proibições | — |
| `www.trf5.jus.br` | 200, padrão do Joomla | — |
| `arquivos.trf5.jus.br` | lido pelo cliente | PDFs do NUGEPNAC |
| `jef.trf5.jus.br` | lido pelo cliente | portal do JEF e da TRU5 |
| `www.trf2.jus.br` | 200, padrão do Drupal | — |
| `static.trf2.jus.br` | lido pelo cliente | PDFs de controle de IRDR e IAC |
| `www10.trf2.jus.br` | — | portal antigo; o conteúdo legado exige login |
| `www.trf4.jus.br` | proíbe `cojef_sumulas_TRU`, `COJEF_sumulas` e outras páginas do COJEF | TRU4 |

### Fontes escolhidas

| Tribunal e tipo | Fonte | Por quê |
|---|---|---|
| TRF6 IRDR e IAC | tabelas da página do NUGEPNAC (`/institucional/nugepnac/`) | única publicação; HTML |
| TRF5 IRDR e IAC | PDFs "Levantamento do quantitativo de IRDRs / IACs", lidos a partir da página `/index.php/nugepnac/irdr-e-iac` | não há página nem dado estruturado; o nome do PDF muda a cada atualização, por isso o endereço é lido da página |
| TRF2 súmulas | página `/trf2/consultas-e-servicos/sumulas-do-trf2` | HTML oficial |
| TRU2 súmulas | página `/trf2/artigo/pres/sumulas` | HTML oficial |
| TRU5 teses | `jef.trf5.jus.br/turmaRegionalDeUniformizacao/teses.php` | HTML oficial |
| TRU6 teses | página "Teses, Súmulas e Representativos" do TRF6 | HTML oficial |

### Fontes não encontradas ou não usadas

| Tribunal e tipo | Situação |
|---|---|
| TRF6 súmulas | o portal não tem página de súmulas do tribunal |
| TRF5 súmulas | o link "Súmulas" do menu volta para a página de legislação |
| TRF2 IRDR e IAC | ver a parada abaixo |
| TRU4 | súmulas proibidas pelo `robots.txt`. O endereço `www2.trf4.jus.br` do link **não** foi usado, porque seria contornar a proibição. A "Consolidação dos entendimentos da TRU4" é um `.doc`, formato sem regra de extração aprovada. Os representativos estão numa planilha `.xls` de 2017. |
| TRU1 e TRU3 | ficam nos sites do TRF1 (`robots.txt` proíbe) e do TRF3 (sem resposta) |
| TRU5 e TRU6 súmulas | não publicadas; só teses (e representativos, na TRU6) |
| Representativos de controvérsia da TRU6 | fora do escopo do brief, que pede súmulas e teses das TRUs; ficam como pendência |
| Enunciados das Turmas Recursais da 6ª Região (PDF) | fora do escopo do brief; os asteriscos do PDF não têm legenda; ficam como pendência |

## Parada — IRDR e IAC do TRF2 (`AGENTS` 7.1, item 3)

**Fonte:** a página "Precedentes do TRF2" liga três PDFs: IRDR admitidos (de 2022), IAC e IRDR suscitados (de 07/10/2026).

**O problema:**
- **IRDR admitidos e IAC:** cada PDF tem uma página só, montada em blocos. O `pypdf` entrega os campos de temas diferentes fora de ordem: rótulos, teses e números de processo aparecem misturados, sem dizer a que tema pertencem. O texto sai inteiro, mas não dá para atribuir cada tese ao seu tema.
- **IRDR suscitados:** é uma tabela regular, com número de ordem, processo, situação ("ADMITIDO (Tema 1)") e assunto, mas sem questão nem tese.

**Pergunta ao dono:** como coletar os IRDR e IAC do TRF2?
- (a) Aprovar uma regra de extração por posição na página (por exemplo, o modo `layout` do `pypdf` ou as coordenadas de cada linha). Seria uma regra nova, fora de `pdf_pypdf_v1`.
- (b) Coletar só a tabela de IRDR suscitados, sem texto: número do tema, processo e situação. O texto viria depois.
- (c) Manter `SEM_COLETA_AUTOMATICA` até a conferência com o Pangea/BNP do CNJ (brief 032).

As súmulas do TRF2 e da TRU2 foram coletadas e fechadas normalmente.

## Fase 2 — Crítica

- **Identificador pelo número do processo.** A decisão do dono (opção a) foi dada para o TRF6. Apliquei a mesma regra aos IRDR do TRF5 e às teses da TRU5, que também não têm numeração própria (decisão 1).
- **Numeração oficial nova no TRF6.** Durante a execução, a página do TRF6 passou a numerar os IAC ("IAC/TRF6 n.01"). Os IAC usam o número oficial, como em todos os tribunais. Se um incidente já estivesse no banco pelo número do processo, grava-se `LIGACAO` entre os dois identificadores, conforme a decisão do dono. Nenhum IAC estava no banco antes, então nenhuma `LIGACAO` real foi gravada; o caminho está testado.
- **Regras próprias de site** (decisão 2 do dono):
  - `trf5_v1`, para os PDFs do TRF5;
  - nas páginas do TRF2, da TRU2 e da TRU6, só `html_v1`, corte das pontas e retirada da marca de situação, todas regras já aprovadas.
- **Referências no texto.** As referências de processo e de publicação que a TRU2 e a TRU6 põem dentro do parágrafo do verbete **ficam no texto**. Nenhuma regra única as separa em todos os itens, e o texto continua idêntico ao publicado.
- **Espécie e nível.** `TESE` da família TRU entrou sem nível, como o brief autoriza ("teses (`TESE`, sem nível)"). `SUMULA` de TRU já tinha `10_Sumula_TRU`. Nenhuma espécie nova foi criada.

## Fase 3 — Implementação

| Arquivo | Conteúdo |
|---|---|
| `fontes/trf6_temas.py`, `trf6_irdr.py`, `trf6_iac.py` | tabelas do NUGEPNAC do TRF6; número oficial ou processo; `LIGACAO` |
| `fontes/trf5_temas.py`, `trf5_irdr.py`, `trf5_iac.py` | regra `trf5_v1` nos PDFs de levantamento |
| `fontes/trf2_paginas_sumulas.py`, `trf2_sumulas.py`, `tru2_sumulas.py` | páginas de súmulas do portal do TRF2 |
| `fontes/tru_teses.py`, `tru5_teses.py`, `tru6_teses.py` | gravação comum das teses das TRUs e leitura de cada página |
| `cli.py` | 10 fontes novas no `coletar` e no `coletar todas` |
| `vocabularios/conversao_situacao.json` | 1.17 → 1.20: prefixos do TRF ("tese firmada", "determinada a inclusão do feito na pauta", "cancelada", "observação: enunciado alterado", "observação: a súmula"), "sem marca" do TRF2 e família `TRU` nova |
| `vocabularios/conversao_especie.json` | 1.7 → 1.8: `TESE` / `TRU`, sem nível |
| `vocabularios/certificacao.json` | 1.0 → 1.3: fontes sem coleta e não encontradas desta onda |

### Regra `trf5_v1`

Aplicada igual a todos os itens, sobre o texto do `pypdf`:

1. **Páginas:** a capa (página 1) sai. O cabeçalho "LEVANTAMENTO DO QUANTITATIVO DE …" sai da primeira linha de cada página, e as páginas são juntadas com `\n`.
2. **Títulos de grupo:** "IRDR <ano>" e "IAC <ano>" não pertencem a nenhum item.
3. **Começo do item:** a linha que é só o número do processo (IRDR) ou "IAC Nº <n>" (IAC).
4. **Rótulos:**
   - "Situação", "Processo Paradigma", "Questão submetida a / julgamento" (em duas linhas), "Tese" ou "Tese firmada", "Anotações" (com ou sem "NUGEPNAC") e "Observações / NUGEPNAC";
   - datas, que podem ocupar duas linhas e às vezes ficam sem valor.
5. **Conteúdo:** as linhas até o próximo rótulo, linha em branco ou item, com as quebras como o `pypdf` as entrega.
6. **Linha fora de rótulo:** o item é rejeitado (`QUEBRA_COLETA`).
7. **Texto:** a tese; sem ela, a questão; sem as duas, o item fica sem texto. É o caso do IAC 3, que só tem anotações.

**Conferência:** nenhuma linha ficou fora de rótulo nos 34 IRDR e 3 IAC reais.

## Fase 4 — Testes

| Arquivo | Testes |
|---|---|
| `tests/fontes/test_trf6.py` | 9 |
| `tests/fontes/test_trf5.py` | 8 (PDF sintético) |
| `tests/fontes/test_trf2.py` | 6 |
| `tests/fontes/test_tru_teses.py` | 6 |

**O que os testes cobrem:**
- identificador pelo processo e pelo número oficial;
- `LIGACAO` quando a numeração oficial aparece;
- saltos, duplicidade e linhas fora do padrão;
- texto que atravessa a página;
- marca de situação no título e no começo do verbete;
- súmula só com a notícia do cancelamento;
- tese suspensa;
- desafio anti-robô, `inspecionar` que não grava e conversão de espécie.

## Fase 5 — Certificação

### Gate

```
358 passed in 3.96s
GATE VERDE
```

### Coletas reais (2026-12-01)

| Fonte | Total na fonte | Lidos | Rejeitados | Saltos | Sem texto | 2ª coleta |
|---|---|---|---|---|---|---|
| `trf6-irdr` | 2 linhas | 2 | 0 | — | 0 | zerada |
| `trf6-iac` | 5 linhas | 5 | 0 | 1 (5) | 0 | zerada |
| `trf5-irdr` | 34 itens | 33 | 1 (`DUPLICIDADE`) | — | 0 | zerada |
| `trf5-iac` | 3 itens | 3 | 0 | 0 | 1 | zerada |
| `trf2-sumulas` | 62 títulos | 62 | 0 | 0 | 0 | zerada |
| `tru2-sumulas` | 65 títulos | 65 | 0 | 0 | 1 | zerada |
| `tru5-teses` | 161 blocos | 156 | 5 (4 `DUPLICIDADE`, 1 bloco vazio) | — | 0 | zerada |
| `tru6-teses` | 19 títulos | 19 | 0 | 0 | 0 | zerada |

Nenhuma fonte informa um total próprio, então o total na fonte é o número de itens da lista.

**Primeira coleta dos IAC do TRF6:** rodou antes do ajuste à numeração oficial e rejeitou as 5 linhas (5 `QUEBRA_COLETA`, sem nenhum enunciado gravado). Esses eventos ficam no banco, que é só de acréscimo. A coleta seguinte, com a leitura ajustada, gravou os 5 IAC.

### Conferência por segundo método

| Item | Método | Resultado |
|---|---|---|
| TRF6 IRDR 1003201…, IAC 1, IAC 4 | `textutil` sobre o HTML capturado | contido |
| TRF5 IRDR 0804985…, 0001978…, 0803836… (atravessa a página), IAC 1 | PDFKit | contido |
| TRF2 súmulas 62, 5, 30 | `textutil` | contido |
| TRU2 súmulas 65, 10, 46 | `textutil` | contido |
| TRU5 três primeiras teses por identificador | `textutil` | contido |
| TRU6 teses 5, 6, 16 | `textutil` | contido |

### Situações e conversão

| Tribunal e tipo | Literal | Convertida |
|---|---|---|
| TRF6 | "Tese firmada e arquivado definitivamente" | `vigente` |
| TRF6 | "Admitido"; "Determinada a inclusão do feito na pauta…" | `afetado` |
| TRF5 | "ACÓRDÃO PUBLICADO (MÉRITO)" | `vigente` |
| TRF5 | "ADMITIDO" | `afetado` |
| TRF5 | "INADMITIDO", "NÃO CONHECIDO", "NÃO ACOLHIDO", "PENDENTE DE ANÁLISE" | sem conversão, como "não admitido" nos TRTs |
| TRF2 | "Sem marca…" | `vigente` |
| TRF2 | "CANCELADA: …" | `cancelado` |
| TRF2 | "OBSERVAÇÃO: Enunciado alterado…" | `alterado` |
| TRF2 | "OBSERVAÇÃO: A Súmula nº … altera…" | `vigente` |
| TRU2 | "Sem marca…" | `vigente` |
| TRU2 | "CANCELADA" (título, começo do verbete ou notícia de cancelamento) | `cancelado` |
| TRU5 | "Sem marca…" | `vigente` |
| TRU6 | "Sem marca…" | `vigente` |
| TRU6 | "Suspensa até o julgamento do Tema 1349 pelo STJ." | `suspenso` |

## Pendências

- **TRF2, IRDR e IAC:** parada, aguardando a decisão do dono.
- **TRU6:** representativos de controvérsia (1 hoje) e o PDF de enunciados das Turmas Recursais da 6ª Região. Ficam para um brief que trate de representativos e de turmas recursais.
- **TRU4:** a consolidação dos entendimentos é um `.doc`, sem regra de extração aprovada.
- **TRF5 IRDR 0810999-94.2023.4.05.0000:** aparece duas vezes no PDF, primeiro como "PENDENTE DE ANÁLISE" e depois como "INADMITIDO". Vale o primeiro, e o segundo está no evento `DUPLICIDADE`, com texto e situação.

## Decisões tomadas sem o dono

1. **Número do processo como identificador também no TRF5 (IRDR) e na TRU5 (teses).** Aplica a mesma regra da decisão do TRF6 a incidentes e teses sem numeração própria. Na TRU5, quando a tese cita vários processos, vale o primeiro; o literal inteiro fica em `processo`.
2. **Zeros à esquerda saem do identificador,** pela normalização do contrato (`TRF6:IRDR:9000022…`). O processo literal fica nos campos.
3. **IAC do TRF6 pelo número oficial**, que apareceu durante a execução, com `LIGACAO` automática para um identificador antigo pelo processo, se houver.
4. **Item repetido:** vale o primeiro da página, e o segundo vai para `DUPLICIDADE`.
   - **TRU5:** a página lista as sessões da mais recente para a mais antiga, então vale a tese da sessão mais recente. Em alguns casos o texto mudou entre sessões; a versão antiga fica no evento, com o texto.
   - **TRF5:** vale a mesma regra; ver a pendência acima.
5. **Referências de processo e de publicação ficam no texto** da TRU2 e da TRU6, porque nenhuma regra única as separa. No TRF2, as notas em negrito ("OBSERVAÇÃO:", "CANCELADA:") são parágrafos próprios e vão para `notas`.
6. **Situação literal do TRF2 a partir da nota** ("OBSERVAÇÃO: Enunciado alterado…"), convertida por prefixo da tabela, sem ler o sentido do texto.
7. **Bloco "Tese fixada:" vazio** na página da TRU5 vira `QUEBRA_COLETA`, sem parar a coleta.
8. **TRU1 e TRU3 sem coleta,** porque ficam nos sites do TRF1 e do TRF3. Não procurei domínios alternativos dessas turmas.
9. **Família `TRU`** criada na tabela de situação, só com os literais vistos.
