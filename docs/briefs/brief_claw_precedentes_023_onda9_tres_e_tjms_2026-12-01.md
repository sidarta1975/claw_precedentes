# Brief 023 — Onda 9: Tribunais Regionais Eleitorais e Tribunais de Justiça Militar

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 022

## Objetivo

Coletar súmulas e enunciados dos 27 TREs e dos três Tribunais de Justiça Militar estaduais.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 1 | TRE-AC a TRE-TO (27) | súmulas (`TRE-XX:SUMULA:<n>`, sem nível) |
| 2 | TJMSP, TJMMG, TJMRS | súmulas, IRDR, IAC (`5_IRDR_TJME`, `5_IAC_TJME`) |

## Observações

- O site do TSE bloqueia robôs. Os TREs podem estar na mesma infraestrutura: o bloqueio de um TRE não para os demais.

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

**Claude Sonnet 5.5.** Muitos sites iguais entre si.
