# Brief 029 — Exportação canônica e exportação para o pandora_96

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 028

## Objetivo

Entregar os dados a qualquer consumidor pelo contrato canônico versão 1.0 e, a partir dele, gerar a exportação no formato do `pandora_96` (plano, seção 14 e anexo A).

## Leitura obrigatória

`AGENTS`, plano (seções 7, 14 e anexo A), `docs/contrato_identificador_v1.md`, e só para leitura `~/github/pandora_96/packs/sample/schemas/metadados_all.csv`.

## Especificação

1. **Contrato canônico** `docs/contrato_exportacao_v1.md`, em JSON Lines, um enunciado por linha, com:
   - `external_id`, tribunal, espécie, órgão e número;
   - texto vigente, `texto_tipo` e `sha256_texto`;
   - histórico de versões;
   - situação literal e convertida;
   - campos da fonte;
   - origem (endereço, data e impressão digital da captura);
   - conversões para o pandora e as perdas marcadas.
2. **Comando `exportar canonico`:** grava `dados/exportacoes/canonico_<data>.jsonl` e registra em `entrega`.
3. **Comando `exportar pandora-96`:**
   - grava `dados/exportacoes/pandora_96_<data>/` no formato do anexo A;
   - `precedent_hierarchy` nulo vai com o motivo e `is_qualified_precedent` vai nulo, porque a lista de vinculantes está vazia;
   - **nenhuma escrita no `pandora_96` nem no banco dele**: a importação é feita pelo próprio pandora, por brief dele.
4. **Um consumidor não muda o banco:** a exportação só lê.

## Parada específica

Campo exigido pelo `pandora_96` sem valor possível a partir da fonte: registrar como perda marcada. Se a perda impedir a importação, parar e mostrar ao dono.

## Aceite

1. Gate verde.
2. Testes de contrato: um JSON de exemplo validado.
3. Exportações reais geradas, com contagens e perdas por campo.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Opus 5.5.** Contrato que vários projetos vão usar.
