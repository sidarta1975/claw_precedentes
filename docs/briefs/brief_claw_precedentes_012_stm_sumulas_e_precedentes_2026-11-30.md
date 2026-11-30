# Brief 012 — STM: súmulas e precedentes qualificados

**Projeto:** `claw_precedentes` · **Data:** 2026-11-30 · **Depende de:** brief 009

## Objetivo

Coletar do STM, pela fonte oficial:

- as súmulas (`STM:SUMULA:<n>`, `sumula`, sem nível na escala, motivo "nível inexistente na escala do pandora_96");
- os temas de recurso repetitivo, se o STM os publicar (`STM:TEMA_REPETITIVO:<n>`, `recurso_repetitivo` / `4_Recurso_Repetitivo_STM`).

Edições do Regimento Interno do STM trazem as súmulas (16 até 2019). A fase 1 confere o total atual e se há temas repetitivos, IRDR ou IAC.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md` (seção 4)
2. Brief 009. Valem os itens 1 a 7 da especificação, trocando STF por STM.

## Fontes conhecidas (não conferidas)

- **Regimento Interno com súmulas** (PDF), na base de normas do STM (`www2.stm.jus.br/sislegis/...`) e no repositório `dspace.stm.jus.br`. A edição mais recente encontrada é a 4ª, de 2024.
- **Portal do STM:** `www.stm.jus.br`. A fase 1 procura uma página de súmulas e de precedentes.
- **Preferência:** página oficial de súmulas, se houver; senão, o PDF mais recente do Regimento com súmulas, com a edição e a data registradas em `campos_fonte_json`.

## Decisões fixadas

1. Do PDF do Regimento, só a parte de súmulas é lida. O regimento em si não é coletado.
2. Enunciado = só o verbete. Referências, precedentes e publicação vão para `campos_fonte_json`.
3. Se só existir PDF de uma edição antiga e nenhuma página atualizada, a coleta segue e o relatório diz qual edição foi usada. O nível do tipo fica `PARCIAL` até haver conferência com fonte atual (por exemplo o Pangea/BNP).

## Escopo

Criar `src/claw_precedentes/fontes/stm_sumulas.py` (e `stm_repetitivos.py`, se existirem temas), as fixtures sintéticas em `tests/fixtures/stm/`, os testes e `docs/execucao/execucao_brief_012.md`.

Alterar:

- `cli.py`: `coletar stm-sumulas` (e `stm-repetitivos`), com `--inspecionar`;
- `conversao_especie.json`: `SUMULA` / `STM`;
- `conversao_situacao.json`: família `STM`.

## Quando parar e perguntar

- Fontes oficiais diferentes trazem totais ou textos diferentes.
- O recorte exige regra diferente por súmula.
- Bloqueio: o tipo fica `SEM_COLETA_AUTOMATICA`.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, sem rede.
2. Testes com fixtures: contagens, segunda execução sem gravação, verbete recortado como esperado.
3. Coleta real com fonte e edição usadas, contagens, saltos, literais de situação e três verbetes comparados; segunda coleta zerada.
4. Fechamento: código, depois documentos (brief, relatório, `CONTEXT` e `ESTADO_ATUAL`).

## Execução em 5 fases

`AGENTS`, seção 7. A fase 1 espera o OK do dono.

## Recomendação de execução

**Claude Sonnet 5.5.** É uma fonte pequena.
