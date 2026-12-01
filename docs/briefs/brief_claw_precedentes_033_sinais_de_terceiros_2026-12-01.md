# Brief 033 — Sinais de terceiros: notícias e revistas

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** briefs 027 e 030

## Condição

`aguardando: decisão do dono sobre as fontes de sinal` (plano, etapa 6).

## Objetivo

Acompanhar portais de notícias e revistas de jurisprudência **só como sinal**: título, data e endereço. Cada sinal leva a uma consulta à página oficial do tribunal. Nenhum texto de terceiro é guardado como enunciado.

## Especificação

1. **Lista de fontes de sinal**, decidida pelo dono, em `config.toml`.
2. **Cada sinal** vira um evento ligado ao tribunal. Se citar enunciado conhecido, entra evento `LIGACAO`.
3. **Sinal de enunciado novo** dispara a coleta da fonte oficial daquele tribunal na próxima execução.

## Aceite

Para cada fonte de sinal: sinais gravados, segunda leitura sem duplicar, e um sinal levado até a página oficial.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Sonnet 5.5.** Peça simples, depois da decisão do dono.
