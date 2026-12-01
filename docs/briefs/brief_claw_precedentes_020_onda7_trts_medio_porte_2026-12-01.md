# Brief 020 — Onda 7: TRTs de médio porte

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 019

## Objetivo

Coletar súmulas, teses jurídicas prevalecentes e precedentes qualificados dos TRTs de médio porte.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 7 e 8
2. `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`
3. `docs/roteiro_tribunais_2026-12-01.md`

## Tribunais e tipos

| Ordem | Tribunal | Tipos a coletar |
|---|---|---|
| 1 | TRT09 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 2 | TRT05 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 3 | TRT12 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 4 | TRT06 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 5 | TRT18 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 6 | TRT10 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 7 | TRT07 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |
| 8 | TRT08 | súmulas, teses jurídicas prevalecentes, IRDR, IAC |

## Observações

- Os TRTs costumam usar o mesmo portal da Justiça do Trabalho. Um módulo de apoio comum deve servir a vários.
- Os códigos seguem `court_name` (`TRT09`, com dois dígitos).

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
