# ESTADO ATUAL — claw_precedentes

**Versão:** 2 · **Data:** 2026-11-29 · **Medido em:** 2026-11-29

## 1. O que o software faz

Coleta os temas do STJ (dados abertos) e guarda cada texto e cada mudança de situação com histórico permanente. Vai coletar, guardar com histórico e certificar as súmulas, teses e orientações de todos os tribunais brasileiros, e entregar os dados a qualquer projeto em contrato versionado, no padrão de dados do `pandora_96`.

## 2. O que existe

| Peça | Onde está | Estado | Medição |
|---|---|---|---|
| Plano versão 4 | `docs/plano_claw_precedentes_v4_2026-11-28.md` | aguardando deliberação do comitê | — |
| Briefs 001 a 006 | `docs/briefs/` | executados em 2026-11-29 | 130 testes, GATE VERDE |
| Banco append-only | `src/claw_precedentes/banco/` | pronto | testes com banco temporário |
| Coleta dos temas do STJ | `src/claw_precedentes/fontes/stj_precedentes_qualificados.py` | pronta, testada só com amostra sintética | primeira coleta real pendente |
| Contrato do identificador | `docs/contrato_identificador_v1.md` | versão 1 | — |

## 3. Em andamento

| O quê | Brief | Situação |
|---|---|---|
| Súmulas do STJ (página oficial) | 007 | encerrado na fase 1 em 2026-11-30: site bloqueia robôs (Cloudflare); STJ/SUMULA = `SEM_COLETA_AUTOMATICA` |
| Súmulas do STJ pelo PDF oficial de enunciados (responde sem bloqueio) | 008 | escrito em 2026-11-30, a executar |
| STF: súmulas vinculantes, súmulas e temas de repercussão geral | 009 | escrito em 2026-11-30, a executar |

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
- Escolha definitiva entre os dois `Temas.csv` do STJ: hoje usa o mais recente; confirmar com `--inspecionar` (2026-11-29).

## 8. O que adotou das referências comuns

| Referência | Adotou? | Como ou por que não |
|---|---|---|
| Princípios e texto integral | sim | `AGENTS`, seções 3 e 4 |
| Documentos canônicos com nome do projeto | sim | `AGENTS_`, `CONTEXT_`, `ESTADO_ATUAL_` e `CLAUDE.md` de uma linha |
| Documentos commitados | sim | conflito com o `AGENTS_TEMPLATE` levado ao mantenedor |
| Código copiado do `jurimetria_comum` | sim | brief 002 |
| `porteiro` | sim | briefs de classificação |
