# Execução do brief 013 — Onda 1: TNU

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** súmulas e temas representativos da TNU coletados pelas fontes oficiais do CJF.

| Tipo | Lidos | Gravados | Saltos | Segunda coleta |
|---|---|---|---|---|
| Súmulas | 89 | 89 | 0 | nada novo |
| Temas representativos | 402 | 402 | 0 | nada novo |

- **Questões de ordem:** paradas pela decisão pendente do padrão de coleta (item 3).
- **Nível de certificação:** `CERTIFICADO_COM_RESSALVAS` nos dois tipos (falta a conferência com o Pangea/BNP).
- **Gate:** verde.

## Fase 1 — Proposta

### Acesso

| Endereço | Resultado |
|---|---|
| `www.cjf.jus.br/robots.txt` | o servidor fecha a conexão sem responder (duas tentativas). Pela regra do cliente (brief 006), falha ao ler o `robots.txt` vale como arquivo ausente. |
| `www.cjf.jus.br/` | 302 para `/cjf`, 200 |
| `www.cjf.jus.br/phpdoc/virtus/listaSumulas.php` | redireciona para `www2.cjf.jus.br/phpdoc/virtus/listaSumulas.php`, 200 (`robots.txt` de `www2` conferido pelo cliente no salto) |
| coleção `…/turma-nacional-de-uniformizacao/temas-representativos` | 200 |

- Nenhum desafio anti-robô.
- **Pedidos de levantamento:**
  - 2 ao `robots.txt`;
  - 1 à página inicial;
  - 4 às páginas da TNU (principal, jurisprudência, temas, enunciados);
  - 1 à lista de súmulas e 1 a uma página de súmula;
  - 12 às páginas da coleção de temas, de 40 em 40. A 12ª página, além do fim, repete o tema 402.

### Fontes e escolha

**Dado estruturado:** não há exportação pública da TNU.
- O botão "Exportar Dados" da coleção de temas existe só comentado no HTML.
- O que existe são feeds RSS/Atom com resumo, sem a tese.
- Por isso, pela regra 4.8.4, a fonte é a página oficial.

| Tipo | Fonte | Formato | Total informado | Maior número | Literais de situação |
|---|---|---|---|---|---|
| Súmulas | `listaSumulas.php` (lista) e `sumula.php?nsul=<n>` (página de cada súmula) | HTML ISO-8859-1 | a lista não informa total; 89 linhas | 89 | linha da publicação: "(CANCELADA EM …)", "CANCELADA EM:…", "(ALTERADA EM …)", "ALTERADA NA SESSÃO DE …", "(REVOGADA EM …)" |
| Temas representativos | coleção do portal (Plone), páginas de 10, 20 ou 40 | HTML | o paginador mostra 41 páginas de 10 (401 a 410 temas) | 402 | texto livre na coluna "Situação do tema" (66 literais distintos) |
| Questões de ordem | `phpdoc/virtus/questoesdeordem.php` | — | — | — | não coletadas (`ENUNCIADO`, padrão item 3) |

**Três exemplos por tipo:**
- **Súmulas:**
  - 89, em vigor, com a nota "(A Turma Nacional de Uniformização… aprovação…)";
  - 86, "(CANCELADA EM 26/08/2021)", com a nota "(CANCELAMENTO: …)";
  - 64, "(CANCELADA EM 18/06/2015)", com a nota sem parêntese "CANCELAMENTO: …".
- **Temas:**
  - tema 1, "Julgado", com tese;
  - tema 2, "Julgado", com tese;
  - temas em "Em Julgamento", só com a questão.

### Assinaturas

**`fontes/tnu_sumulas.py`:**
- `ler_lista(html: str) -> list[ItemLista]`
- `ler_pagina(html: str, numero: int) -> PaginaSumula`
- `separar_nota(enunciado: str) -> tuple[str, str | None]`
- `marcas_de_situacao(publicacao: tuple[str, ...]) -> tuple[str, ...]`
- `linhas_de_publicacao(fragmento: str) -> tuple[str, ...]`
- `url_da_sumula(numero: int) -> str`
- `coletar(conexao, pasta_dados, cliente, hoje=None) -> dict[str, Any]`
- `inspecionar(cliente) -> dict[str, Any]`

**`fontes/tnu_temas.py`:**
- `ler_pagina(html: str) -> LeituraPagina`
- `url_da_pagina(inicio: int) -> str`
- `coletar(...)` e `inspecionar(...)`, com as mesmas assinaturas.

**CLI:** `coletar tnu-sumulas|tnu-temas [--inspecionar]`.

### Casos de borda

- `PHPSESSID` nos links da lista: o endereço da página é montado sem ele.
- Página de súmula com `<td>` sem `</td>`: a linha fecha a célula.
- Tema repetido na página além do fim: ignorado se o conteúdo for idêntico; se for diferente, vira `DUPLICIDADE`.
- Tema sem tese: o texto é a questão submetida, com tipo `QUESTAO`.
- Tabela fora do padrão: vira `QUEBRA_COLETA`.

## Fase 2 — Crítica

Conferi a proposta contra o `AGENTS`, o roteiro, o padrão de coleta e o brief. Três pontos foram resolvidos, e estão também em "Decisões tomadas sem o dono":

1. **Nota de julgamento no fim do verbete das súmulas** (9 súmulas). O padrão (item 4) manda histórico e publicação para `campos_fonte_json`. O verbete termina antes da nota, que vai para `nota_julgamento`. É a mesma regra aprovada no brief 012 para o parêntese de publicação do STM.
2. **Situações de temas sem equivalente na tabela do padrão.** "Desafetado" (10) e "Em Revisão …" (8) ficam sem conversão e são listados aqui.
3. **Tipo de documento do tema da TNU.** Usei `tese`, que já existe no vocabulário e é o mesmo do tema de repercussão geral do STF. O padrão (item 5) já fixou "sem nível". Não se criou tipo nem espécie.

Fora isso, nenhum problema.

## Fase 3 — Implementação

**Criados:**
- `src/claw_precedentes/fontes/tnu_sumulas.py`
- `src/claw_precedentes/fontes/tnu_temas.py`

**Alterados:**
- `src/claw_precedentes/cli.py`: subcomandos `tnu-sumulas` e `tnu-temas`.
- `src/claw_precedentes/vocabularios/conversao_especie.json`: versão 1.3, com `TEMA_REPETITIVO` / `TNU` → `tese`, sem nível. `SUMULA` / `TNU` → `9_Sumula_TNU` já existia.
- `src/claw_precedentes/vocabularios/conversao_situacao.json`: versão 1.7, com a família `TNU`. O literal exato é a marca de súmula sem situação. Os prefixos são:

| Prefixo | Conversão |
|---|---|
| cancelada, revogada, cancelado | `cancelado` |
| alterada | `alterado` |
| julgado, transitado em julgado | `vigente` |
| julgado - prejudicado, julgado (representativo prejudicado | sem conversão |
| revisado | `revisado` |
| afetado, em julgamento | `afetado` |
| sobrestado | `suspenso` |

## Fase 4 — Testes

**Criados:** `tests/fontes/test_tnu.py`, com 11 testes, e as fixtures sintéticas `tests/fixtures/tnu/`. Os testes cobrem:
- nota e marcas;
- contagens, salto e segunda coleta sem gravação;
- texto e campos;
- divergência entre lista e página, em que vale a página, e a diferença só de espaços;
- página fora do padrão;
- paginação dos temas, com tese e questão;
- questão que passa a ter tese;
- tabela fora do padrão;
- desafio;
- inspeção sem gravação;
- conversão de espécie.

```
278 passed in 4.18s (fechamento conjunto, commit 139276a)
GATE VERDE
```

## Fase 5 — Certificação

### Coletas reais (2026-12-01)

| Fonte | Pedidos | 1ª coleta | 2ª coleta |
|---|---|---|---|
| `tnu-temas` | 11 páginas de 40 | 402 lidos, 402 enunciados e versões, 0 saltos, 0 erros | 0 novos |
| `tnu-sumulas` | lista + 89 páginas | 89 lidos, 89 enunciados e versões, 0 saltos, 0 erros | 0 novos |

**Falha na primeira tentativa da segunda coleta de súmulas** (execução `20261201-054054-2347f5d4`):
- **Erro:** parou com `database is locked`.
- **Causa:** erro meu. Disparei a coleta do TJSP no mesmo banco enquanto ela rodava.
- **O que ficou gravado:** 10 capturas e o registro de início da execução. O registro de erro também falhou por causa do bloqueio, então essa execução não tem fim gravado. Nada foi apagado.
- **Repetição:** a segunda coleta foi refeita sozinha (`20261201-055031-17068c05`): 89 lidos e 0 novos.
- **Daqui em diante:** coletas reais só em sequência, nunca duas ao mesmo tempo no mesmo banco.

**Lista e página das súmulas:** nas 89 súmulas, o texto da lista, recortado pela mesma regra, é idêntico ao da página. Não houve divergência nem diferença de espaços.

**Temas:**
- 382 com tese (`TESE`) e 20 só com a questão (`QUESTAO`).
- Situação convertida:

| Conversão | Temas |
|---|---|
| `vigente` | 333 |
| `revisado` | 19 |
| `afetado` | 12 |
| `cancelado` | 12 |
| `suspenso` | 5 |
| sem conversão | 21 |

- Os 21 sem conversão: "Desafetado" (9) e "DESAFETADO" (1); "Em Revisão …" (8); "Julgado - Prejudicado …" (2) e "Julgado (Representativo Prejudicado)" (1).

**Súmulas:**
- 74 sem marca, convertidas para `vigente`.
- 15 com marca:
  - 11 `cancelado`: 10 "CANCELADA" e 1 "REVOGADA";
  - 4 `alterado`: "ALTERADA".
- Os 15 literais estão no relatório da coleta. Cada um traz a data, por isso é único.

### Conferência por um segundo método

Usei expressão regular e `html.unescape` sobre o original guardado em `dados/`.

| Item | Resultado |
|---|---|
| tema 1 | igual |
| tema 200 | igual |
| tema 402 | igual |
| súmula 1 | igual |
| súmula 64 | igual; o resto do campo é a nota "CANCELAMENTO: …" |
| súmula 86 | igual; o resto do campo é a nota "(CANCELAMENTO: …)" |

### Classificação

| Tribunal | Tipo | Nível | Motivo |
|---|---|---|---|
| TNU | `SUMULA` | `CERTIFICADO_COM_RESSALVAS` | testes e coleta completos; falta conferência no Pangea/BNP |
| TNU | `TEMA_REPETITIVO` | `CERTIFICADO_COM_RESSALVAS` | idem |
| TNU | questões de ordem (`ENUNCIADO`) | não coletado | parada do padrão, item 3 |

## Decisões tomadas sem o dono

1. **Nota de julgamento fora do verbete das súmulas.** É o trecho final que começa por "(A Turma Nacional de Uniformização", "(CANCELAMENTO:", "(REVOGAÇÃO:", "(ALTERAÇÃO:" ou, sem parêntese, "CANCELAMENTO:", "REVOGAÇÃO:" ou "ALTERAÇÃO:" depois de ponto. Vai para `nota_julgamento`. Afeta 9 súmulas: 31, 32, 60, 61, 63, 64, 86, 88 e 89.
2. **Situação da súmula.** É a última linha da publicação que começa por CANCELADA, ALTERADA ou REVOGADA, literal e com a data. As demais linhas vão para `publicacao`.
3. **Texto guardado.** É o da página de cada súmula (regra 9). O da lista serve de conferência (`texto_lista_igual`).
4. **Paginação dos temas.** Usa o maior tamanho que a página oferece (40) e para na primeira página com menos de 40.
5. **Situações de temas sem conversão.** "Desafetado", "Em Revisão" e "Julgado - Prejudicado" ficam sem conversão.
6. **Tipo de documento do tema.** `tese`, já existente.
7. **`robots.txt` do CJF que não responde.** Tratado como ausente, pela regra do cliente aprovada no brief 006.

## Pendências

- **Questões de ordem da TNU:** aguardando a decisão do dono sobre `ENUNCIADO` por órgão (padrão, item 3).
- **Conferência no Pangea/BNP:** quando houver credencial (brief 032).
- **Commit de código:** o `scripts/fechar_tarefa.sh 013` recusou fechar só os arquivos da TNU, porque os do TJSP (brief 014) já estavam na árvore. Para não contornar a recusa, o código dos briefs 013 e 014 vai num único commit, com o número 014. Os documentos deste brief têm commit próprio.


## Retomada (2026-12-01)

As paradas deste brief foram resolvidas pelas decisões do dono de 2026-12-01. Ver `docs/execucao/execucao_retomada_paradas_2026-12-01.md`.
