# Brief 011 — TSE: súmulas

**Projeto:** `claw_precedentes` · **Data:** 2026-11-30 · **Depende de:** brief 009

## Objetivo

Coletar as súmulas do TSE, em vigor e canceladas, pela fonte oficial. Identificador `TSE:SUMULA:<n>`. Conversão para o pandora: `sumula`, sem nível na escala (motivo: "nível inexistente na escala do pandora_96").

Fontes de terceiros indicam 72 súmulas editadas e cerca de 65 vigentes. Isso não é fonte, só ordem de grandeza: a contagem que vale é a da fonte oficial.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md` (seção 4)
2. Brief 009. Valem os itens 1 a 7 da especificação, trocando STF por TSE.

## Fontes conhecidas (não conferidas)

- **Página:** `https://www.tse.jus.br/legislacao/codigo-eleitoral/sumulas/sumulas-do-tse`
- **PDF:** `https://www.tse.jus.br/legislacao/arquivos/tse-sumulas-do-tse-em-pdf`
- As súmulas do TSE costumam trazer, junto do enunciado, a resolução de aprovação, assinaturas de ministros, publicação e notas ("NE") sobre cancelamento ou alteração. Tudo isso vai para `campos_fonte_json`. O enunciado é só o texto do verbete.

## Decisões fixadas

1. Enunciado = só o verbete. Preâmbulo ("O TRIBUNAL SUPERIOR ELEITORAL, usando das atribuições..."), assinaturas, publicação e notas ficam fora do texto, com rótulo literal em `campos_fonte_json`. A fase 1 mostra onde cada parte começa e termina, para o dono aprovar o recorte.
2. Súmula cancelada sem verbete: segue o brief 007, item 5.
3. A marca de situação segue o brief 009.

## Escopo

Criar `src/claw_precedentes/fontes/tse_sumulas.py`, as fixtures sintéticas em `tests/fixtures/tse/`, os testes e `docs/execucao/execucao_brief_011.md`.

Alterar:

- `cli.py`: `coletar tse-sumulas`, com `--inspecionar`;
- `conversao_especie.json`: `SUMULA` / `TSE`;
- `conversao_situacao.json`: família `TSE`.

## Quando parar e perguntar

- O recorte do verbete exige regra diferente para súmulas diferentes.
- Total lido diferente do total informado.
- Página e PDF com textos diferentes.
- Bloqueio: o tipo fica `SEM_COLETA_AUTOMATICA`.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, sem rede.
2. Testes com fixtures: contagens, segunda execução sem gravação, verbete sem preâmbulo nem assinatura, cancelada marcada.
3. Coleta real com contagens, saltos, literais de situação e três verbetes comparados com a fonte; segunda coleta zerada.
4. Fechamento: código, depois documentos (brief, relatório, `CONTEXT` e `ESTADO_ATUAL`).

## Execução em 5 fases

`AGENTS`, seção 7. A fase 1 espera o OK do dono, principalmente para o recorte do verbete.

## Recomendação de execução

**Claude Sonnet 5.5.** É uma fonte pequena, que segue o modelo das anteriores.
