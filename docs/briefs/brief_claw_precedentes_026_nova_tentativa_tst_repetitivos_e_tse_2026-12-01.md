# Brief 026 — Nova tentativa única: repetitivos do TST e robots.txt do TSE

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** briefs 010 e 011

## Condição

`aguardando: não antes de 07/12/2026`.

## Objetivo

Uma única nova tentativa, sem insistência:

1. **Repetitivos do TST** (IRR, IAC e IRDR), com o intervalo de 10 a 15 s do domínio, pelo módulo `tst_repetitivos.py` que já existe;
2. **Uma leitura do `robots.txt` do TSE.**

## Especificação

- **Repetitivos do TST:** se responderem, segue a coleta, a segunda coleta e o fechamento, pelo brief 010. Se bloquearem, ficam `SEM_COLETA_AUTOMATICA` em definitivo, com a cobertura pelo Pangea/BNP.
- **TSE:** se o `robots.txt` responder e permitir, o brief 011 volta para a fila como `pendente`. Se não, fica como está.
- **Nenhuma outra tentativa** neste brief.

## Aceite

Relatório com os pedidos feitos, as respostas e a decisão tomada para cada um.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Sonnet 5.5.** Tarefa curta.
