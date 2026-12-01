# Brief 025 — STF: controle concentrado (ADI, ADC, ADO e ADPF)

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 009

## Objetivo

Coletar as decisões de mérito do STF em controle concentrado, com efeito vinculante (art. 927, I, do CPC), como enunciados: `STF:ADI:<n>`, `STF:ADC:<n>`, `STF:ADO:<n>` e `STF:ADPF:<n>`, com conversão para `acordao` e `1_<classe>_STF`.

## O que é o enunciado

1. **Tese de julgamento**, quando o STF fixou uma e a fonte a publica (`texto_tipo = TESE`).
2. **Ementa do acórdão de mérito**, quando não houver tese (`texto_tipo = EMENTA`).
3. **Fora:** ação sem julgamento de mérito (extinta, não conhecida, em tramitação). Fica registrada só na ficha da fonte, com a contagem.

## Leitura obrigatória

`AGENTS` (seções 4 e 7), brief 009, plano (seção 4).

## Especificação

1. **Levantamento:** procurar no portal do STF uma lista oficial das ações de controle concentrado julgadas no mérito, com tese ou ementa, em formato estruturado, página ou PDF. Respeitar o `robots.txt`, que proíbe `/processos`.
2. **Se não houver lista oficial acessível** que permita chegar à tese ou à ementa sem passar por `/processos`, o tipo fica `SEM_COLETA_AUTOMATICA` e a cobertura fica para o Pangea/BNP.
3. **Dispositivo, modulação e data do trânsito**, quando vierem na fonte: literais em `campos_fonte_json`, sem interpretação.
4. **Um módulo por classe ou um módulo comum**, como o levantamento indicar.

## Parada específica

O enunciado definido acima é a regra deste brief. Se a fonte oferecer outro texto que pareça mais adequado (por exemplo um "resumo" do próprio STF), não trocar: parar e mostrar ao dono.

## Aceite

1. Gate verde.
2. Testes com fixtures.
3. Coleta real por classe, com contagens e três textos conferidos, ou o registro de `SEM_COLETA_AUTOMATICA`.
4. Segunda coleta zerada.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Opus 5.5.** Volume grande e escolha delicada do texto.
