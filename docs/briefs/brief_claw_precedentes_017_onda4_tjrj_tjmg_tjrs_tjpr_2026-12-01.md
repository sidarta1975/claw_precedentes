# Brief 017 — Onda 4: TJRJ, TJMG, TJRS e TJPR

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 016

## Objetivo

Coletar súmulas e precedentes qualificados dos demais Tribunais de Justiça de grande porte.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 11 | TJRJ | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 12 | TJMG | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 13 | TJRS | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 14 | TJPR | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |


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
