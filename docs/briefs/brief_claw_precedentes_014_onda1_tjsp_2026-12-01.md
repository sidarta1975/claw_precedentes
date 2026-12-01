# Brief 014 — Onda 1: TJSP

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 013

## Objetivo

Coletar as súmulas e os precedentes qualificados do Tribunal de Justiça de São Paulo, o maior tribunal do país.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 2 | TJSP | súmulas, IRDR, IAC; enunciados de turmas só depois da decisão do padrão, item 3; súmulas das Seções de Direito Privado, Público e Criminal, se numeradas à parte (registrar como órgão no relatório e parar se a numeração repetir entre seções) |

## Observações

- O TJSP mantém páginas de súmulas e do NUGEPNAC (núcleo de precedentes) e publica PDFs de súmulas por seção. A fase de levantamento decide a fonte pela regra do padrão.
- Se as súmulas forem numeradas por seção com números repetidos, isso exige espécie por órgão: é parada (padrão, item 3).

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
