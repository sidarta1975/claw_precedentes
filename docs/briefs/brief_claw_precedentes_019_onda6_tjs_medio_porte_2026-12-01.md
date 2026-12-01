# Brief 019 — Onda 6: Tribunais de Justiça de médio porte

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 018

## Objetivo

Coletar súmulas e precedentes qualificados dos Tribunais de Justiça de médio porte, na ordem do roteiro. A ordem é confirmada pelo Painel Justiça em Números no início do brief e registrada no relatório.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 1 | TJSC | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 2 | TJBA | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 3 | TJGO | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 4 | TJPE | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 5 | TJDFT | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 6 | TJCE | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 7 | TJES | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 8 | TJMT | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 9 | TJMS | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 10 | TJPA | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |
| 11 | TJMA | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3 |

## Observações

- Antes de coletar, agrupar os onze sites por estrutura técnica (padrão, item 1.4) e registrar os grupos na tabela `fonte`.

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
