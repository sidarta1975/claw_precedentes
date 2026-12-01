# Brief 018 — Onda 5: TRF6, TRF5, TRF2 e Turmas Regionais de Uniformização

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 017

## Objetivo

Completar a Justiça Federal: os três TRFs restantes e as seis Turmas Regionais de Uniformização dos JEFs.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 15 | TRF6 | súmulas, IRDR, IAC |
| 16 | TRF5 | súmulas, IRDR, IAC |
| 17 | TRF2 | súmulas, IRDR, IAC |
| 18 | TRU1 a TRU6 | súmulas (`TRUn:SUMULA:<n>`, `10_Sumula_TRU`) e teses (`TESE`, sem nível) |

## Observações

- As TRUs ficam nos sites dos respectivos TRFs. O tribunal da TRU é `TRUn` no vocabulário `court_name`.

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

**Claude Opus 5.5.** Muitos sites diferentes e decisões de recorte de texto.
