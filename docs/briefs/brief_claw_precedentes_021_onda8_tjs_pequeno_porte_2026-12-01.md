# Brief 021 — Onda 8: Tribunais de Justiça de pequeno porte

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 020

## Objetivo

Coletar súmulas e precedentes qualificados dos Tribunais de Justiça de pequeno porte.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 1 | TJPB | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 2 | TJRN | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 3 | TJAL | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 4 | TJPI | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 5 | TJSE | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 6 | TJRO | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 7 | TJAM | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 8 | TJTO | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 9 | TJAC | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 10 | TJAP | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 11 | TJRR | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |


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

**Claude Sonnet 5.5.** Sites menores, que seguem os modelos das ondas anteriores.
