# Brief 022 — Onda 8: TRTs de pequeno porte

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 021

## Objetivo

Coletar súmulas, teses jurídicas prevalecentes e precedentes qualificados dos TRTs de pequeno porte.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 1 | TRT11 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 2 | TRT13 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 3 | TRT14 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 4 | TRT16 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 5 | TRT17 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 6 | TRT19 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 7 | TRT20 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 8 | TRT21 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 9 | TRT22 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 10 | TRT23 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 11 | TRT24 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |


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

**Claude Sonnet 5.5.** Mesmo portal dos TRTs da onda 7.
