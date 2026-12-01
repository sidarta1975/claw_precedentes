# Execução do brief 015 — Onda 2: TRF3, TRF4 e TRF1

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:**

| Tribunal | Situação | Detalhe |
|---|---|---|
| **TRF4** | coletado | 136 súmulas, 38 IRDR e 13 IAC; segunda coleta zerada; `CERTIFICADO_COM_RESSALVAS` |
| **TRF3** | `SEM_COLETA_AUTOMATICA` | o servidor não respondeu ao robô (tempo esgotado no `robots.txt` e na página inicial) |
| **TRF1** | `SEM_COLETA_AUTOMATICA` | o `robots.txt` só libera buscadores nomeados e proíbe todos os outros robôs |

Gate verde.

## Fase 1 — Proposta

### Acesso

| Domínio | Resultado |
|---|---|
| `www.trf3.jus.br` | Duas leituras do `robots.txt` em momentos diferentes, cada uma com duas tentativas: todas terminaram em `ReadTimeout`. Uma leitura da página inicial (duas tentativas) também terminou em `ReadTimeout`. Não se insistiu. |
| `www.trf1.jus.br` | `robots.txt` 200: regras só para Googlebot, AdsBot-Google, Googlebot-Image, Bingbot e DuckDuckBot, e `User-agent: *` / `Disallow: /`. Nada além do `robots.txt` foi pedido. |
| `www.trf4.jus.br` | `robots.txt` 200; proíbe `/trf4/processos/`, `/trf4/upload/` e algumas consultas específicas, mas nenhum endereço usado aqui. Nenhum desafio. |

**Pedidos ao TRF4 no levantamento:**
- `robots.txt`;
- página inicial;
- página do NUGEPNAC;
- listas de IRDR e IAC;
- página de súmulas.

### Fontes do TRF4

| Tipo | Fonte | Formato | Total | Maior número | Literais de situação |
|---|---|---|---|---|---|
| Súmulas | `controlador.php?acao=sumulas_trf4` | HTML ISO-8859-1, uma página | 136 rótulos `<strong>SÚMULA n</strong>` | 136 | marca "(*) X" no fim de uma linha de publicação: Cancelada, Alteração, Revisão, "Revisão da SÚMULA 17", "Revisada. Ver SÚMULA 32"; sem marca nas demais |
| IRDR | `controlador.php?acao=irdr_listar` | HTML, todos os temas numa página | 38 tabelas | 38 | Transitado em julgado, Cancelado, Acórdão publicado (REsp Pendente), Acórdão publicado (mérito), Sobrestado por tema STJ, Admitido |
| IAC | `controlador.php?acao=iac_listar` | idem | 13 tabelas | 13 | idem, mais "Sobrestado por tema STF" |

- **Escolha da fonte:** não há dado estruturado público, então valem as páginas oficiais. Os PDFs de "inadmitidos" são de ordem inferior e não foram usados.
- **Três exemplos por tipo:**
  - súmulas 136 (com precedentes em PDF), 42 ("(*) Revisão") e 1;
  - IRDR 1 (tese) e 38;
  - IAC 13.

### Assinaturas

**`fontes/trf4_sumulas.py`:**
- `ler_pagina(html) -> list[SumulaTrf4]`
- `coletar(...)` e `inspecionar(...)`

**`fontes/trf4_temas.py`** (apoio comum):
- `ConfigTemas`
- `ler_lista(html) -> tuple[list[Tema], list[tuple[int, str, str]]]`
- `coletar(...)` e `inspecionar(...)`

**`fontes/trf4_irdr.py` e `fontes/trf4_iac.py`:** módulos finos.

**CLI:** `coletar trf4-sumulas|trf4-irdr|trf4-iac [--inspecionar]`.

## Fase 2 — Crítica

1. **Situações de súmula ambíguas.** "Revisão" (súmula 42) e "Revisão da SÚMULA 17" não dizem se a súmula foi revista ou se é ela que revê outra. Ficaram sem conversão, e o literal está guardado. "Revisada. Ver SÚMULA 32" → `revisado`, como na tabela do padrão ("revisada"). "Alteração" → `alterado`. "Cancelada" → `cancelado`.
2. **Situações dos temas:**
   - "Transitado em julgado" e "Acórdão publicado …" → `vigente`;
   - "Cancelado" → `cancelado`;
   - "Sobrestado …" → `suspenso`;
   - "Admitido" → `afetado`.

   Todas seguem a tabela do padrão.
3. **`SUMULA` / `TRF`.** O motivo era "nível pendente de decisão do dono (anexo B do plano)". Foi trocado por "nível inexistente na escala do pandora_96", porque o padrão de coleta (item 5) já decidiu: súmula de TRF fica sem nível. O nível continua nulo.

Fora isso, nenhum problema.

## Fase 3 — Implementação

**Criados:**
- `src/claw_precedentes/fontes/trf4_sumulas.py`
- `src/claw_precedentes/fontes/trf4_temas.py`
- `src/claw_precedentes/fontes/trf4_irdr.py`
- `src/claw_precedentes/fontes/trf4_iac.py`

**Alterados:**
- `src/claw_precedentes/cli.py`
- `src/claw_precedentes/vocabularios/conversao_situacao.json`: versão 1.9, com a família `TRF`.
- `src/claw_precedentes/vocabularios/conversao_especie.json`: versão 1.5, com o motivo de `SUMULA` / `TRF`.

## Fase 4 — Testes

**Criados:** `tests/fontes/test_trf4.py`, com 7 testes, e as fixtures sintéticas `tests/fixtures/trf4/`. Os testes cobrem:
- súmulas com publicação, precedentes e marcas;
- IRDR com tese e com questão, incluindo as datas em duas linhas;
- IAC;
- tabela fora do padrão;
- página sem súmulas;
- desafio;
- inspeção sem gravação;
- conversões.

```
285 passed in 5.05s
GATE VERDE
```

## Fase 5 — Certificação

### Coletas reais (2026-12-01, um pedido por coleta)

| Fonte | 1ª | 2ª |
|---|---|---|
| `trf4-sumulas` | 136 enunciados e versões, 0 saltos, 0 erros | 0 novos |
| `trf4-irdr` | 38 enunciados e versões (37 teses, 1 questão) | 0 novos |
| `trf4-iac` | 13 enunciados e versões (13 teses) | 0 novos |

### Situação

**Súmulas:**

| Literal | Conversão | Quantidade |
|---|---|---|
| sem marca | `vigente` | 127 |
| Cancelada | `cancelado` | 5 |
| Alteração | `alterado` | 1 |
| Revisada. Ver SÚMULA 32 | `revisado` | 1 |
| Revisão | sem conversão | 1 |
| Revisão da SÚMULA 17 | sem conversão | 1 |

**IRDR:**

| Situação | Conversão | Quantidade |
|---|---|---|
| Transitado em julgado | `vigente` | 15 |
| Acórdão publicado (REsp Pendente) | `vigente` | 4 |
| Acórdão publicado (mérito) | `vigente` | 3 |
| Cancelado | `cancelado` | 13 |
| Sobrestado por tema STJ | `suspenso` | 2 |
| Admitido | `afetado` | 1 |

**IAC:**

| Situação | Conversão | Quantidade |
|---|---|---|
| Transitado em julgado | `vigente` | 6 |
| Acórdão publicado | `vigente` | 3 |
| Sobrestado por tema STJ ou STF | `suspenso` | 4 |

### Conferência por um segundo método

Usei expressão regular e `html.unescape` sobre o original guardado. Todos iguais:
- súmulas 1, 42 e 136;
- IRDR 1 e 38;
- IAC 13.

### Classificação

| Tribunal | Tipo | Nível | Motivo |
|---|---|---|---|
| TRF4 | `SUMULA`, `IRDR`, `IAC` | `CERTIFICADO_COM_RESSALVAS` | falta conferência no Pangea/BNP |
| TRF3 | todos | `SEM_COLETA_AUTOMATICA` | 2026-12-01: tempo esgotado no `robots.txt` e na página inicial |
| TRF1 | todos | `SEM_COLETA_AUTOMATICA` | 2026-12-01: `robots.txt` proíbe todos os robôs fora da lista de buscadores |

## Decisões tomadas sem o dono

1. **TRF3 fora.** Tempo esgotado em todas as tentativas foi tratado como falta de acesso, e não como `robots.txt` ausente. O cliente permitiria seguir, mas o site não respondeu nem à página inicial. Fica `SEM_COLETA_AUTOMATICA`, sem nova tentativa hoje.
2. **TRF1 fora.** Não procurei outro domínio do TRF1, porque seria contornar a proibição.
3. **Situações sem conversão.** "Revisão" e "Revisão da SÚMULA 17" ficam sem conversão.
4. **Motivo de `SUMULA` / `TRF`.** Atualizado para o texto do padrão de coleta (item 5).
5. **Texto de tema.** É "Tese Fixada" ou, se vazia, a "Controvérsia" (`QUESTAO`).

## Pendências

- **TRF3:** uma nova tentativa num outro dia, junto com o brief 026, se o dono quiser.
- **TRF1:** sem coleta automática; fica coberto pelo Pangea/BNP (brief 032).
- **Conferência no Pangea/BNP do TRF4:** brief 032.
