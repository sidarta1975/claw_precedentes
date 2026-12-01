# Brief 024 — STF: temas de repercussão geral sem tese

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 009

## Objetivo

Coletar os 163 temas de repercussão geral que faltam na lista de teses (números de 38 a 1454 registrados em `salto_numeracao`). São temas ainda sem tese, com o mérito pendente. O texto é a questão do tema (`texto_tipo = QUESTAO`), e a situação é o literal da fonte.

## Leitura obrigatória

`AGENTS` (seções 4 e 7), brief 009, `docs/execucao/execucao_brief_009.md`.

## Especificação

1. **Fonte:** a página oficial de cada tema no portal do STF (pesquisa de repercussão geral), respeitando o `robots.txt`, que proíbe `/processos`. Se a página do tema estiver sob caminho proibido, os temas ficam `SEM_COLETA_AUTOMATICA` e o brief termina.
2. **Para cada tema:** a descrição ou questão, a situação, o processo paradigma e as datas, todos literais em `campos_fonte_json`.
3. **Saltos:** um tema coletado aqui não apaga o salto registrado antes; entra um evento que liga os dois. O tema que já tiver tese na coleta seguinte da lista de teses vira nova versão (`TESE`), pela regra normal.
4. **Mesmo identificador** `STF:TEMA_RG:<n>`, com o módulo `fontes/stf_temas_sem_tese.py`.

## Aceite

1. Gate verde.
2. Testes com fixtures.
3. Coleta real com os 163 temas, ou o motivo de cada um que faltar.
4. Segunda coleta zerada.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Sonnet 5.5.** Fonte do mesmo portal já conhecido.
