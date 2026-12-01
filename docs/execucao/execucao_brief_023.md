# Execução do brief 023 — Onda 9: TREs e Tribunais de Justiça Militar

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** 9 súmulas do TJMMG. Todo o resto ficou sem coleta:
- **27 TREs:** o `robots.txt` responde 403 em todos, como no TSE.
- **TJMSP:** o `robots.txt` proíbe.
- **TJMRS:** só há uma súmula jurisdicional, em PDF; as demais "súmulas" são de julgamento administrativo.
- **IRDR e IAC dos TJMs:** não encontrados.

Gate verde (387 testes). Banco: 10.281 enunciados e 12.572 eventos.

| Tribunal | Súmulas | IRDR | IAC |
|---|---|---|---|
| TRE-AC a TRE-TO (27) | `SEM_COLETA_AUTOMATICA` (`robots.txt` 403) | — | — |
| TJMSP | `SEM_COLETA_AUTOMATICA` (`robots.txt`) | idem | idem |
| **TJMMG** | **9** (regra `tjmmg_v1`) | não encontrado (página do NUGEP sem lista) | idem |
| TJMRS | pendência técnica (1 súmula em PDF) | não encontrado | idem |

| Commit | Conteúdo |
|---|---|
| `1a043b2` | súmulas do TJMMG, `SUMULA`/TJM sem nível, família de situação TJM, `certificacao.json` 1.8 |

## Fase 1 — Levantamento

| Site | Resultado |
|---|---|
| `www.tre-<uf>.jus.br` (27) | `AcessoProibido` em todos, porque o `robots.txt` responde 403 (infraestrutura do TSE). O bloqueio foi conferido site a site. |
| TJMSP | `AcessoProibido` |
| TJMMG | página `/sumulas/` em HTML, com 9 súmulas; página do NUGEP com boletins, sem lista de IRDR ou IAC |
| TJMRS | categoria "Súmulas" dos atos da Presidência: uma "Súmula nº 1" de 2025, em PDF, e dezenas de "Súmula do Julgamento nº …/Adm" (atos administrativos) |

## Fase 2 — Crítica

- **Regra `tjmmg_v1`:**
  - corta o conteúdo em `</article>`, porque sem esse corte o rodapé entrava na última súmula;
  - o verbete são as linhas depois do título até "Referência legislativa", "Precedente" ou a nota de aprovação entre parênteses;
  - as linhas restantes vão para `depois_do_texto`.
- **Espécie e nível.** O brief fixa o nível de IRDR e IAC de TJM, mas não o de súmula. Acrescentei `SUMULA`/TJM sem nível, com o mesmo motivo das súmulas de TJ, TRF e TRT ("nível inexistente na escala do pandora_96"). Não escolhi nível nenhum.
- **Módulo comum.** `tru_teses` passou a aceitar espécie e tipo de texto na configuração (padrão `TESE`). Os testes das TRUs e do TRT6 continuam passando.

## Fase 5 — Certificação

- **Gate:** `387 passed`, `GATE VERDE`.
- **`tjmmg-sumulas`:**
  - primeira coleta: 9 súmulas lidas, sem saltos;
  - segunda coleta: zerada;
  - conferência pelo `textutil`: as súmulas 1, 5 e 9 estão contidas.

## Pendências

- **TJMRS:** a súmula 1, em PDF.
- **TREs:** a releitura do `robots.txt` pode entrar na nova tentativa única do brief 026, junto com o TSE, se o dono quiser.

## Decisões tomadas sem o dono

1. **`SUMULA`/TJM sem nível,** como as súmulas dos outros ramos.
2. **"Súmulas do Julgamento …/Adm" do TJMRS não coletadas,** porque são atos administrativos.
3. **Os 27 TREs foram conferidos um a um.** O bloqueio de um não foi presumido para os outros, como manda o brief.
