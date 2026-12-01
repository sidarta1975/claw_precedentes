# Execução do brief 014 — Onda 1: TJSP

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** súmulas, IRDR e IAC do TJSP coletados pelas fontes oficiais.

| Tipo | Lidos | Gravados | Detalhe | Saltos | Última coleta |
|---|---|---|---|---|---|
| Súmulas | 165 | 165 | 4 revogadas, sem texto | 0 | nada novo |
| IRDR | 64 | 64 | 54 com tese, 10 só com a questão | 0 | nada novo |
| IAC | 6 | 6 | 5 com tese, 1 só com a questão | 0 | nada novo |

- **Turma de Uniformização (enunciados):** parada pela decisão pendente do padrão de coleta (item 3).
- **Nível de certificação:** `CERTIFICADO_COM_RESSALVAS` nos três tipos.
- **Gate:** verde.

Neste brief foi corrigido um defeito de acesso no cliente HTTP (seção "Correção no cliente HTTP").

## Fase 1 — Proposta

### Acesso

| Endereço | Resultado |
|---|---|
| `www.tjsp.jus.br/robots.txt` | 200. Proíbe `/Segmento/`, `/Concursos`, `/Handlers` e `/Nugep/Nugep/Contato`; nenhum caminho usado aqui é proibido. **O arquivo começa com BOM (U+FEFF).** |
| `www.tjsp.jus.br/` | 200 |
| `/NugepNac/Irdr` e `/NugepNac/Iac` | 200 |
| `/NugepNac/Irdr/DetalheTema?codigoNoticia=…` | 200 |
| `/Download/Portal/Biblioteca/Biblioteca/Legislacao/SumulasTJSP.pdf` | 200, `application/pdf` |

- Nenhum desafio anti-robô.
- **Pedidos de levantamento (14):**
  - `robots.txt`;
  - página inicial;
  - as duas listas;
  - o PDF;
  - 8 páginas de detalhe de amostra (IRDR 1, 13, 35, 42, 51 e 64; IAC 1 e 2).

### Correção no cliente HTTP (descoberta no levantamento)

**O defeito:**
- O `urllib.robotparser` não reconhece a linha `User-agent: *` quando o arquivo começa com BOM.
- Nesse caso, todas as proibições do `robots.txt` seriam ignoradas.
- No TJSP, isso liberaria `/Segmento/` e os demais caminhos proibidos.

**O que foi feito:**
- **Correção:** `coleta/http.py` passou a retirar o BOM antes de interpretar o arquivo.
- **Teste:** `test_robots_com_bom_continua_proibindo`.
- **Acessos:** nenhum caminho proibido do TJSP foi pedido antes da correção. Antes dela, o único pedido ao domínio foi o próprio `robots.txt`.

O arquivo não está listado no brief. Foi alterado porque a regra 4.8 do `AGENTS` não pode ficar sem efeito. A alteração está em "Decisões tomadas sem o dono".

### Fontes e escolha

| Tipo | Fonte | Formato | Total informado | Maior número | Literais de situação |
|---|---|---|---|---|---|
| Súmulas | PDF da Biblioteca (link "Súmulas" do portal) | PDF, 20 páginas, "(Atualizada em 16/09/2025)" | não informado; 165 rótulos | 165 | "REVOGADA" no lugar do texto; sem marca nas demais |
| IRDR | lista `/NugepNac/Irdr` ("Incidentes admitidos") e página de detalhe de cada tema | HTML | não informado; 64 itens | 64 | último parêntese em maiúsculas do título: TRÂNSITO EM JULGADO, MÉRITO JULGADO, TEMA CANCELADO, PREJUDICADO, REVISADO TEMA 35 IRDR; 5 sem marca |
| IAC | lista `/NugepNac/Iac` e páginas de detalhe | HTML | não informado; 6 itens | 6 | TRÂNSITO EM JULGADO, MÉRITO JULGADO, TEMA CANCELADO |
| Turma de Uniformização | `/NugepNac/NugepNac/Precedentes` | — | — | — | não coletada (`ENUNCIADO`, padrão item 3) |

**Escolha da fonte:**
- **Súmulas:** não há página nem dado estruturado, só o PDF (regra 4.8.4).
- **IRDR e IAC:** página de cada tema. As "tabelas em PDF" (admitidos e inadmitidos) são de ordem inferior e não foram usadas.

**Seções:** as súmulas são do Órgão Especial, com numeração única de 1 a 165. Não há súmulas numeradas por seção, então a parada prevista no brief não se aplica.

**Três exemplos por tipo:**
- **Súmulas:** 1 (texto de 4 linhas), 17 ("REVOGADA" com nota de sessão) e 165 (última, seguida da data de atualização).
- **IRDR:**
  - 1: tese longa;
  - 13: tese do TJSP mais teses do STJ e do STF;
  - 42: cancelado, só com a questão.
- **IAC:** 1 (tese), 2 (cancelado) e 3 (rótulo "Tese Firmada").

### Assinaturas

**`fontes/tjsp_sumulas.py`:**
- `ler_pdf(paginas: list[str]) -> LeituraPdf`
- `coletar(conexao, pasta_dados, cliente, hoje=None) -> dict[str, Any]`
- `inspecionar(cliente) -> dict[str, Any]`

**`fontes/tjsp_temas.py`** (apoio comum a IRDR e IAC):
- `ConfigTemas`
- `ler_lista(html, config) -> list[ItemLista]`
- `ler_detalhe(html, item) -> Detalhe`
- `campos_rotulados(fragmento) -> tuple[tuple[str, str], ...]`
- `situacao_do_titulo(titulo) -> str`
- `coletar(...)` e `inspecionar(...)`

**`fontes/tjsp_irdr.py` e `fontes/tjsp_iac.py`:** módulos finos sobre o apoio comum.

**CLI:** `coletar tjsp-sumulas|tjsp-irdr|tjsp-iac [--inspecionar]`.

## Fase 2 — Crítica

Conferi a proposta contra o `AGENTS`, o roteiro, o padrão de coleta e o brief:

1. **Cabeçalho de página no PDF.**
   - O PDF repete o cabeçalho "PODER JUDICIÁRIO … - n -" em todas as páginas.
   - Nenhuma súmula atravessa página: cada página começa num rótulo.
   - Assim, cada súmula termina no próximo rótulo ou no fim da sua página, e nada é retirado de dentro de um texto. Fica dentro de `pdf_pypdf_v1` com corte de pontas.
   - Texto sem rótulo no começo de uma página, depois do cabeçalho, faz a coleta parar. Isso é tratado e testado.
2. **"(Atualizada em 16/09/2025)" no fim da última página.** É a data do documento, não parte da súmula 165. Vai para `atualizacao_documento`.
3. **Situação dos temas sem marca no título** (5 IRDR pendentes).
   - A lista se chama "Incidentes admitidos".
   - Por isso o literal é "Admitido (lista de incidentes admitidos do TJSP)", convertido em `afetado`, como "admitido" na tabela do padrão.
4. **Conversões novas na família `TJ`:**
   - "TRÂNSITO EM JULGADO" e "MÉRITO JULGADO" → `vigente`;
   - "TEMA CANCELADO" e "REVOGADA" → `cancelado`;
   - "REVISADO …" → `revisado`;
   - "PREJUDICADO" → sem conversão.

   Todas seguem a tabela do padrão (item 4).
5. **`SUMULA` / `TJ`.** Não existia em `conversao_especie.json`. Entrou com nível nulo e o motivo "nível inexistente na escala do pandora_96", como o padrão (item 5) já fixa. Não se escolheu nível.

## Fase 3 — Implementação

**Criados:**
- `src/claw_precedentes/fontes/tjsp_sumulas.py`
- `src/claw_precedentes/fontes/tjsp_temas.py`
- `src/claw_precedentes/fontes/tjsp_irdr.py`
- `src/claw_precedentes/fontes/tjsp_iac.py`

**Alterados:**
- `src/claw_precedentes/cli.py`
- `src/claw_precedentes/vocabularios/conversao_especie.json`: versão 1.4
- `src/claw_precedentes/vocabularios/conversao_situacao.json`: versão 1.8
- `src/claw_precedentes/coleta/http.py`: BOM do `robots.txt`

### Defeito encontrado e corrigido depois da primeira coleta

A regra de escolha da tese tinha dois defeitos:

1. **Rótulo exato.** Procurava só "Tese firmada", com essa caixa. Não reconhecia "Tese Firmada", "Teses Firmadas", "Teses firmadas (TJSP)" nem "Teses firmadas no Tema 4 - IRDR". Por isso **15 temas julgados foram gravados como questão** (IAC 3 a 6; IRDR 4, 33, 36, 38, 40, 45, 47, 48, 53, 54 e 58).
2. **Outros tribunais por extenso.** O filtro de "tese de outro tribunal" reconhecia só as siglas STJ, STF e TST. Por isso, no **IRDR 11**, gravou a "Tese firmada no Superior Tribunal de Justiça (Tema 1016)" no lugar das "Teses firmadas no TJSP".

**Correção:**
- O rótulo é aceito sem diferença de maiúsculas, no singular ou no plural.
- Ficam excluídos os rótulos que citam STJ, STF ou TST, por sigla ou por extenso, "Repetitivo" ou "Repercussão".

**Recoleta:**
- **Simulação antes de coletar:** sobre os originais guardados, apontou as 15 mudanças de tipo.
- **Terceira coleta:** gravou 16 versões novas (4 IAC e 12 IRDR), as 15 mudanças mais a troca de texto do IRDR 11.
- **Quarta coleta:** nada novo.
- **Conferência final:** sobre os 70 temas, o texto guardado é igual ao que a regra final produz. Em 59 temas, o rótulo escolhido é do TJSP; os 11 sem tese ficam com a questão.
- As versões antigas continuam no banco (só acréscimo), seguidas das corrigidas.

## Fase 4 — Testes

**Criados:**
- `tests/fontes/test_tjsp.py`, com 11 testes.
- Fixtures sintéticas em `tests/fixtures/tjsp/`. O PDF é gerado pelo gerador sintético do brief 008.

**Os testes cobrem:**
- situação do título;
- variantes de rótulo de tese;
- campos rotulados;
- IRDR com tese, com questão e pendente;
- página que não confere;
- IAC;
- PDF com revogada e data de atualização;
- texto solto no começo de página;
- desafio;
- inspeção sem gravação;
- conversões.

**Também:** 1 teste novo em `tests/coleta/test_http.py`.

```
278 passed in 4.18s
GATE VERDE
```

## Fase 5 — Certificação

### Coletas reais (2026-12-01)

| Fonte | Pedidos por coleta | 1ª | 2ª | 3ª (regra corrigida) | 4ª |
|---|---|---|---|---|---|
| `tjsp-sumulas` | 1 PDF | 165 enunciados, 161 versões, 4 sem texto | 0 novos | — | — |
| `tjsp-iac` | lista + 6 páginas | 6 enunciados e versões | 0 novos | 4 versões | 0 novos |
| `tjsp-irdr` | lista + 64 páginas | 64 enunciados e versões | 0 novos | 12 versões | 0 novos |

Nenhum erro, nenhum salto.

### Situação

| Tipo | Literal | Conversão | Quantidade |
|---|---|---|---|
| Súmulas | sem marca | `vigente` | 161 |
| Súmulas | REVOGADA (17, 67, 100 e 102) | `cancelado` | 4 |
| IRDR | TRÂNSITO EM JULGADO | `vigente` | 38 |
| IRDR | MÉRITO JULGADO | `vigente` | 16 |
| IRDR | admitido sem marca | `afetado` | 5 |
| IRDR | TEMA CANCELADO | `cancelado` | 3 |
| IRDR | REVISADO TEMA 35 IRDR | `revisado` | 1 |
| IRDR | PREJUDICADO | sem conversão | 1 |
| IAC | TRÂNSITO EM JULGADO | `vigente` | 3 |
| IAC | MÉRITO JULGADO | `vigente` | 2 |
| IAC | TEMA CANCELADO | `cancelado` | 1 |

### Conferência por um segundo método

| Item | Método | Resultado |
|---|---|---|
| súmula 1 | PDFKit do macOS (Swift), extração independente do `pypdf` | igual, salvo espaços |
| súmula 92 | idem | igual, salvo espaços |
| súmula 165 | idem | igual, salvo espaços |
| IRDR 1 | expressão regular e `html.unescape` sobre o original | contido no texto da página |
| IRDR 64 | idem | contido |
| IAC 1 | idem | contido |

### Classificação

| Tribunal | Tipo | Nível | Motivo |
|---|---|---|---|
| TJSP | `SUMULA` | `CERTIFICADO_COM_RESSALVAS` | PDF oficial de 16/09/2025; falta conferência no Pangea/BNP |
| TJSP | `IRDR` | `CERTIFICADO_COM_RESSALVAS` | idem |
| TJSP | `IAC` | `CERTIFICADO_COM_RESSALVAS` | idem |
| TJSP | enunciados da Turma de Uniformização | não coletado | parada do padrão, item 3 |

## Decisões tomadas sem o dono

1. **BOM no `robots.txt`.** Corrigi o `coleta/http.py`, que não estava no escopo do brief, para retirar o BOM antes de interpretar o arquivo. Sem isso, o TJSP (e qualquer site com BOM) teria as proibições ignoradas.
2. **Fim de cada súmula no PDF.** Cada súmula termina no próximo rótulo ou no fim da página. A data "(Atualizada em …)" vai para `atualizacao_documento`.
3. **Situação dos temas sem marca no título.** O literal é "Admitido (lista de incidentes admitidos do TJSP)", convertido em `afetado`.
4. **Rótulo da tese.** É o primeiro rótulo "Tese(s) firmada(s)" que não cita outro tribunal. Os demais campos, inclusive as teses do STJ e do STF, vão para `campos_fonte_json`.
5. **Commit de código conjunto.** O `scripts/fechar_tarefa.sh 013` recusou fechar só os arquivos da TNU, porque os do TJSP já estavam na árvore. Para não contornar a recusa, o código dos briefs 013 e 014 vai num único commit, com o número 014. Os documentos ficam separados por brief.

## Pendências

- **Enunciados da Turma de Uniformização do TJSP:** aguardando a decisão do dono sobre `ENUNCIADO` por órgão.
- **Incidentes inadmitidos e pendentes:** estão só numa "tabela em PDF" e não foram coletados. A lista coletada é a de admitidos.
- **Conferência no Pangea/BNP:** brief 032.


## Retomada (2026-12-01)

As paradas deste brief foram resolvidas pelas decisões do dono de 2026-12-01. Ver `docs/execucao/execucao_retomada_paradas_2026-12-01.md`.
