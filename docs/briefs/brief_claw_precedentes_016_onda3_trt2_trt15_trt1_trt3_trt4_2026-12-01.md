# Brief 016 — Onda 3: TRT2, TRT15, TRT1, TRT3 e TRT4

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 015

## Objetivo

Coletar súmulas, teses jurídicas prevalecentes e precedentes qualificados dos cinco TRTs de maior volume.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 6 | TRT2 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 7 | TRT15 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 8 | TRT1 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 9 | TRT3 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 10 | TRT4 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |

## Observações

- Usar o intervalo por domínio, de 10 a 15 s, se algum site bloquear por ritmo, como aconteceu no TST.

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
