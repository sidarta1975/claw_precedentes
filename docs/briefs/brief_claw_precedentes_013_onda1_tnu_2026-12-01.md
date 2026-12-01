# Brief 013 — Onda 1: TNU

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** briefs 006 a 012

## Objetivo

Coletar a jurisprudência uniformizada da Turma Nacional de Uniformização dos Juizados Especiais Federais (TNU), mantida pelo Conselho da Justiça Federal (CJF).

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 1 | TNU | súmulas (`TNU:SUMULA:<n>`, `9_Sumula_TNU`); temas representativos (`TNU:TEMA_REPETITIVO:<n>`, sem nível), com tese ou questão; questões de ordem, se numeradas (`TNU:ENUNCIADO`, só depois da decisão do padrão, item 3) |

## Observações

- **Fontes prováveis:** o portal do CJF (`www.cjf.jus.br`), com páginas de súmulas e de temas representativos da TNU. O CJF também oferece exportação de dados da TNU, que o plano manda conferir (etapa 4). Se essa exportação for estruturada e pública, ela é a fonte preferida.
- **Família:** `TNU` em `conversao_situacao.json` e `conversao_especie.json`.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, só com fixtures sintéticas e sem rede.
2. Para cada tribunal e tipo coletado:
   - testes com fixtures;
   - coleta real;
   - segunda coleta zerada;
   - três textos conferidos por um segundo método.
3. Relatório com, por tribunal e tipo:
   - fonte escolhida e motivo;
   - totais informados e lidos;
   - saltos;
   - literais de situação e conversão;
   - nível de certificação;
   - seção "Decisões tomadas sem o dono".
4. Fechamento por tribunal (código, depois documentos), com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Execução

Modo automático (`AGENTS`, seção 7). Só as paradas da seção 7.1 interrompem um tribunal; os demais seguem.

## Recomendação de execução

**Claude Opus 5.5.** Fonte nova, com súmulas e temas e possível exportação estruturada.
