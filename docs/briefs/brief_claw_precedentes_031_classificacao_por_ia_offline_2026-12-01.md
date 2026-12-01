# Brief 031 — Classificação por IA offline

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 029

## Objetivo

Classificar os enunciados coletados nos campos do `pandora_96` que a fonte não traz, e apontar duplicidades, com IA local (plano, seção 11).

A IA **nunca escreve nem altera texto jurídico**: só preenche campos de classificação, com o trecho literal que justifica.

## Leitura obrigatória

`AGENTS`, plano (seção 11), `~/github/porteiro_local/docs/INTEGRACAO.md`, `src/claw_precedentes/comum/llm/`.

## Especificação

1. **Campos:** `legal_category_1` e `legal_category_2`, pelos vocabulários copiados. Nunca o tipo nem a hierarquia, que vêm de tabela fixa (regra 12).
2. **Modelo:** o mesmo do M02.4 do pandora (`qwen2.5:7b`), temperatura 0, `num_ctx` fixo, porta 11435, sempre depois de `cabe <modelo> --porta 11435 --json` do `porteiro` (códigos 0, 1, 2 e 3 conforme a integração).
3. **Saída:** JSON validado contra o vocabulário. Valor fora do vocabulário é rejeitado e registrado.
4. **Gravação:** uma linha em `classificacao`, com `modelo`, `prompt_versao`, `confianca` e `trechos_json`, e um evento `CLASSIFICACAO`.
5. **Duplicidade:**
   - primeiro pela identidade;
   - depois pelo texto padronizado igual;
   - depois MinHash e LSH (`comum/texto`), com parâmetros em configuração.
   - A IA só opina na faixa de dúvida. O resultado é evento `DUPLICIDADE` ou `LIGACAO`, nunca fusão.
6. **Amostra de controle:** 50 enunciados classificados à mão pelo próprio relatório, por regra explícita, para medir a concordância. Só depois disso roda o acervo todo.

## Parada específica

Concordância abaixo de 80% na amostra: parar e mostrar ao dono antes de classificar o acervo.

## Aceite

1. Gate verde.
2. Testes com o provedor falso do `comum/llm`, sem modelo.
3. Relatório da amostra e, se aprovada, contagens do acervo.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Opus 5.5.** Primeira peça com IA; exige controle de qualidade.
