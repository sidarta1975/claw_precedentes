# Brief 032 — Pangea/BNP do CNJ: carga e conferência

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** credencial de leitura do CNJ

## Condição

`aguardando: credencial de leitura do CNJ, pedida pelo dono`.

## Objetivo

Usar o Banco Nacional de Precedentes do CNJ (plano, etapa 2):

1. para cobrir o que está sem coleta automática (TSE, repetitivos do TST e o que mais ficar bloqueado);
2. para conferir tudo o que foi coletado nos sites, o que leva os níveis de `CERTIFICADO_COM_RESSALVAS` para `CERTIFICADO`.

## Especificação

1. **Teste de viabilidade** pelos cinco requisitos do plano (etapa 2, item 3), com os cancelados incluídos.
2. **Carga** pelo canal oficial, com a credencial em `config.toml` (fora do git).
3. **Divergência entre o Pangea e a página oficial:** prevalece a página oficial (regra 9), e entra evento `DIVERGENCIA`.
4. **Enunciado que só existe no Pangea:** é gravado com a fonte `pangea`, e o nível do tribunal registra isso.

## Aceite

Pelo plano, etapa 2: todos os enunciados disponíveis estão no banco, com origem registrada, e uma segunda carga não duplica nada.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Opus 5.5.** Fonte nacional com credencial.
