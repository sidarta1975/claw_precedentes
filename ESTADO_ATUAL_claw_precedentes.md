# ESTADO ATUAL — claw_precedentes

**Versão:** 3 · **Data:** 2026-11-30 · **Medido em:** 2026-11-30

## 1. O que o software faz

Coleta temas e súmulas do STJ e súmulas vinculantes, súmulas e teses de repercussão geral do STF, e guarda cada texto e cada mudança de situação com histórico permanente. Vai coletar, guardar com histórico e certificar as súmulas, teses e orientações de todos os tribunais brasileiros, e entregar os dados a qualquer projeto em contrato versionado, no padrão de dados do `pandora_96`.

## 2. O que existe

| Peça | Onde está | Estado | Medição |
|---|---|---|---|
| Plano versão 4 | `docs/plano_claw_precedentes_v4_2026-11-28.md` | aguardando deliberação do comitê | — |
| Briefs 001 a 009 | `docs/briefs/` | executados (007 encerrado na fase 1) | 203 testes, GATE VERDE |
| Banco append-only | `src/claw_precedentes/banco/` | pronto | — |
| Contrato do identificador | `docs/contrato_identificador_v1.md` | versão 1 | — |
| Repositório | `github.com/sidarta1975/claw_precedentes` | `main` igual a `origin/main` | — |

### Acervo coletado (coletas reais de 2026-11-30)

| Tribunal | Espécie | Fonte | Enunciados | Saltos | Nível |
|---|---|---|---|---|---|
| STJ | temas (repetitivo, IAC, controvérsia, SIRDR, PUIL) | dados abertos, `Temas.csv` | 2.363 | — | coletado |
| STJ | súmulas | PDF oficial de enunciados | 676 | 0 | coletado |
| STJ | súmulas | página oficial | — | — | `SEM_COLETA_AUTOMATICA` (Cloudflare) |
| STF | súmulas vinculantes | página oficial | 63 | 0 | coletado |
| STF | súmulas | página oficial | 736 | 0 | coletado |
| STF | temas de repercussão geral com tese | JSON da página de teses | 1.292 | 163 (temas sem tese) | coletado |
| TST | súmulas | Livro de Súmulas, OJs e PNs (RTF oficial, 26/09/2025) | 463 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | OJs (Pleno 13, SBDI-1 421, SBDI-1T 79, SBDI-2 158, SDC 38) | idem | 709 (67 canceladas sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | precedentes normativos | idem | 120 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | IRR, IAC e IRDR | páginas do NUGEPAC | — | — | `SEM_COLETA_AUTOMATICA` em 2026-11-30 (bloqueio após 37 pedidos); nova tentativa única prevista |
| TSE | súmulas | página oficial e PDF em `www.tse.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-11-30 (`robots.txt` responde 403, Akamai); releitura única prevista |
| STM | súmulas | página oficial (`www.stm.jus.br/processos/sumulas`) | 18 (6 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` (selo "Expirado"; conferir com Pangea/BNP) |
| STM | temas repetitivos, IRDR, IAC | — | — | — | não encontrados em fonte permitida (`jurisprudencia.stm.jus.br` proíbe tudo) |
| TNU | súmulas | lista e página de cada súmula (CJF) | 89 (11 canceladas, 4 alteradas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TNU | temas representativos | coleção oficial do CJF | 402 (382 com tese) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | súmulas | PDF oficial (16/09/2025) | 165 (4 revogadas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | IRDR | lista e páginas do NUGEPNAC | 64 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | IAC | lista e páginas do NUGEPNAC | 6 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | súmulas | página oficial | 136 (5 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | IRDR | lista oficial | 38 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | IAC | lista oficial | 13 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF3 | todos | `www.trf3.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (tempo esgotado) |
| TRF1 | todos | `www.trf1.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt proíbe) |
| TRT4 | súmulas | página oficial | 142 (35 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT4 | teses jurídicas prevalecentes | página oficial | 9 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT1 | todos | `www.trt1.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt 403) |
| TRT2 | súmulas e teses | página oficial | — | — | parado: recorte por item (brief 016) |
| TRT15 | súmulas | PDF oficial (versão compilada 15/06/2026) | 146 (25 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT15 | IRDR, IAC | `pje.trt15.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt 403) |
| TRT3 | súmulas e teses | páginas oficiais | — | — | parado: estrutura varia por item (brief 016) |
| TJMG | súmulas | PDF oficial (nov/2026) | 93 (10 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | IRDR | página de temas admitidos | 38 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | IAC | página de temas admitidos | 6 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | súmulas | PDF em /static/ | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt) |
| TJRJ | todos | `www.tjrj.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (certificado TLS não verificável) |
| TJPR | IRDR | página de IRDR admitidos | — | — | parado: texto corrido (brief 017) |

Em todas as fontes, a segunda coleta gravou 0 enunciados, 0 versões, 0 eventos e 0 saltos.

## 3. Em andamento

Fila de briefs em `docs/fila_briefs.md` (briefs 013 a 033), processada em modo automático pelo Claude Code (`AGENTS`, seção 7) com o padrão `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md` e o roteiro `docs/roteiro_tribunais_2026-12-01.md`.

## 4. Parado

| O quê | Motivo |
|---|---|
| Exportação real para o `pandora_96` | depende dos briefs 080 a 086 do `pandora_96` e do preenchimento do identificador externo nos 2.896 documentos da planilha do dono |

## 5. Decisões em vigor

- Banco próprio, só de acréscimo, independente de consumidor (2026-11-28).
- Padrão de dados e de classificação do `pandora_96` (2026-11-28).
- Identificador estável `TRIBUNAL:ESPECIE[:ORGAO]:NUMERO`, órgão em segmento próprio (2026-11-29).
- Nenhum `INSERT OR REPLACE` no código de gravação (2026-11-29).
- Modelo local igual ao do M02.4 do `pandora_96`, porta 11435, com consulta ao `porteiro` (2026-11-28).

## 6. Regras próprias do projeto

- Ver `AGENTS_claw_precedentes.md`, seção 4.

## 7. Pendências

- Decisões do dono listadas no anexo B do plano (2026-11-28).
- Destino da cópia de segurança (2026-11-28).
- Tabela de situação do STJ e lista de valores de `tipoPrecedente`: preencher depois da primeira coleta real (2026-11-29).
- Súmulas do STJ: sem fonte automática; caminhos sem contornar o bloqueio são pedido ao STJ ou Pangea/BNP (2026-11-30).
- Nova tentativa única dos repetitivos do TST e releitura única do `robots.txt` do TSE, juntas, em outro dia a decidir pelo dono (2026-11-30).
- Enunciados de turmas (questões de ordem da TNU, Turma de Uniformização do TJSP): parados até a decisão sobre `ENUNCIADO` por órgão (2026-12-01).
- Súmulas do STM: conferir as 18 com o Pangea/BNP (2026-12-01).
- Súmulas do TSE: cobertas pelo Pangea/BNP até haver fonte oficial permitida (2026-11-30).
- Escolha definitiva entre os dois `Temas.csv` do STJ: hoje usa o mais recente; confirmar com `--inspecionar` (2026-11-29).

## 8. O que adotou das referências comuns

| Referência | Adotou? | Como ou por que não |
|---|---|---|
| Princípios e texto integral | sim | `AGENTS`, seções 3 e 4 |
| Documentos canônicos com nome do projeto | sim | `AGENTS_`, `CONTEXT_`, `ESTADO_ATUAL_` e `CLAUDE.md` de uma linha |
| Documentos commitados | sim | conflito com o `AGENTS_TEMPLATE` levado ao mantenedor |
| Código copiado do `jurimetria_comum` | sim | brief 002 |
| `porteiro` | sim | briefs de classificação |
