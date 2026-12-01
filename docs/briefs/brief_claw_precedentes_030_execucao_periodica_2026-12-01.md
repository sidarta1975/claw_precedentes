# Brief 030 — Execução periódica das coletas

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** briefs 027 e 028

## Objetivo

Rodar todas as coletas sozinho, de madrugada, uma vez por semana, em sequência, e deixar o resultado no comando de situação.

## Especificação

1. **Comando `coletar todas`:**
   - roda as fontes na ordem do roteiro, cada uma isolada, porque a falha de uma não para as outras;
   - respeita os intervalos de cada domínio;
   - grava um resumo em `dados/relatorios/`.
2. **`scripts/coleta_semanal.sh`** chama `coletar todas` e depois `copia-seguranca`, se o destino estiver configurado.
3. **Modelo de LaunchAgent** `config/launchd/com.claw_precedentes.coleta.plist.exemplo`: domingo às 3h, sem caminho absoluto no repositório (marcadores substituídos na instalação).
4. **Instalação:** é do dono (`AGENTS`, seção 2). O relatório traz os comandos explicados em linguagem simples.

## Aceite

1. Gate verde.
2. `coletar todas` real uma vez, com o tempo total.
3. Uma fonte simulada com falha não interrompe as demais (teste).

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Sonnet 5.5.** Peça operacional.
