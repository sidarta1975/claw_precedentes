# Execução do brief 022 — Onda 8: TRTs de pequeno porte

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** 309 enunciados de 8 TRTs, pelo Pangea do TRT4 (decisão 1 do dono). Ficaram de fora:
- **TRT13 e TRT22:** o `robots.txt` proíbe o acesso, e o Pangea não os tem.
- **TRT16:** o Pangea não o tem. As 4 súmulas estão em PDF, e IRDR e IAC estão no `precedentesWeb`; fica como pendência técnica.

| Tribunal | Súmulas | Teses | IRDR | IAC |
|---|---|---|---|---|
| TRT11 | 29 (2 rejeitadas) | 3 | 18 | 1 |
| TRT13 | `robots.txt` | — | — | — |
| TRT14 | 8 | 7 | 4 | — |
| TRT16 | pendência técnica (PDF) | — | pendência (`precedentesWeb`) | pendência |
| TRT17 | 62 (3 saltos) | — | — | — |
| TRT19 | 8 | 4 | 1 (3 saltos) | 4 |
| TRT20 | — | — | 20 | — |
| TRT21 | 9 | — | 8 (4 saltos) | 1 |
| TRT22 | `robots.txt` | — | — | — |
| TRT23 | 47 (1 salto) | 4 | 8 | 4 |
| TRT24 | 38 | — | 13 | 8 |

"—" quer dizer que o Pangea não tem documento e que não há página oficial levantada.

- **Coletas:** a segunda coleta foi zerada nos 23 pares.
- **Gate:** verde (385 testes).
- **Nível:** `CERTIFICADO_COM_RESSALVAS`.
- **Banco depois do brief:** 10.272 enunciados, 10.179 versões, 12.563 eventos e 190 saltos.

| Commit | Conteúdo |
|---|---|
| `6969447` | 23 pares no `coletar todas`; lacunas em `certificacao.json` 1.7 |

## Fase 1 — Levantamento

- **Pangea:** inspecionei os 44 pares (11 órgãos × 4 espécies). 23 têm documentos.
- **Sites oficiais dos órgãos sem dados no Pangea:**

| Site | Resultado |
|---|---|
| `www.trt13.jus.br` | `robots.txt` proíbe |
| `www.trt22.jus.br` | `robots.txt` proíbe |
| `www.trt16.jus.br` | súmulas num PDF de 3 páginas (4 súmulas: verbete entre aspas, precedentes e resoluções); IRDR e IAC no `precedentesWeb` (JSF com sessão), como no TRT4 |

## Fase 2 — Crítica

- **Os mesmos critérios do brief 020.** O Pangea é a fonte onde tem dados. A página oficial prevalece, e a conferência com ela fica pendente.
- **Duas súmulas do TRT11 rejeitadas.** O Pangea traz o número como "1Transit." e "2Transit.". O identificador recusa esse formato, e cada uma virou um `QUEBRA_COLETA` com a linha. Não corrigi o número, porque isso seria deduzir o dado.

## Fase 5 — Certificação

**Gate:** `385 passed`, `GATE VERDE`.

**Coletas:** 23 pares em duas rodadas. A primeira gravou 309 enunciados e 11 saltos; a segunda não gravou nada.

**Conferência por segundo método:** TRT17 súmula 1, TRT23 tese 1 e TRT20 IRDR 1 foram lidos de novo do JSON do Pangea guardado. Os três estão contidos.

## Pendências

- **TRT16:** as 4 súmulas em PDF e IRDR e IAC no `precedentesWeb`.
- **TRT11:** súmulas 1 e 2, com número inválido no Pangea, que conferem com a página oficial quando houver.
- **Conferência com as páginas oficiais:** dos TRTs coletados pelo Pangea.

## Decisões tomadas sem o dono

1. **Pangea como fonte de todos os pares que ele cobre,** como no brief 020.
2. **Número inválido no Pangea é rejeitado, e não corrigido.** As súmulas 1 e 2 do TRT11 ficam fora até haver fonte com número válido.
3. **Súmulas do TRT16 como pendência técnica.** São só 4 e exigiriam uma regra própria de PDF.
