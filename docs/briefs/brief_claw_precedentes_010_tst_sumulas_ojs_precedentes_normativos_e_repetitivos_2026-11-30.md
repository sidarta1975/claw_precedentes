# Brief 010 — TST: súmulas, orientações jurisprudenciais, precedentes normativos e recursos repetitivos

**Projeto:** `claw_precedentes` · **Data:** 2026-11-30 · **Depende de:** brief 009 (regra de acesso, `extracao_html`, `extracao_pdf`, `registrar_saltos`)

## Objetivo

Coletar do TST, por fontes oficiais, os enunciados que consolidam a jurisprudência trabalhista:

| Tipo | Espécie | Identificador | Conversão para o pandora |
|---|---|---|---|
| Súmula | `SUMULA` | `TST:SUMULA:<n>` | `sumula` / sem nível (pendente de decisão do dono, anexo B do plano) |
| Orientação jurisprudencial | `OJ` | `TST:OJ:<órgão>:<n>` | `orientacao_jurisprudencial` / `6_OJ_TST` |
| Precedente normativo | `PRECEDENTE_NORMATIVO` | `TST:PRECEDENTE_NORMATIVO:<n>` | `precedente_normativo` / sem nível |
| Tema de recurso de revista repetitivo (IRR) | `TEMA_REPETITIVO` | `TST:TEMA_REPETITIVO:<n>` | `recurso_repetitivo` / `4_Recurso_Repetitivo_TST` |
| IAC e IRDR do TST, se a fonte trouxer | `IAC` / `IRDR` | `TST:IAC:<n>` / `TST:IRDR:<n>` | `tese` / `irdr`, sem nível |

O caminho é o mesmo das fontes do STJ e do STF: original guardado, texto igual à fonte, versões, situação, saltos e eventos. Uma segunda coleta não grava nada.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md` (seção 4, regra de acesso)
2. `docs/briefs/brief_claw_precedentes_009_stf_sumulas_vinculantes_sumulas_e_repercussao_geral_2026-11-30.md`. Valem os itens 1 a 7 da especificação, trocando STF por TST.
3. `docs/execucao/execucao_brief_009.md`

## Fontes conhecidas (não conferidas pela máquina que escreveu este brief)

- **Portal do TST:** `www.tst.jus.br`, com páginas de súmulas, de OJs por órgão e de precedentes normativos. A fase 1 localiza os endereços.
- **Livro oficial de súmulas, OJs e PNs** (PDF), mantido pela Comissão de Jurisprudência e de Precedentes Normativos.
- **Recursos repetitivos:** tabela completa de IRRs publicada pelo TST em PDF (por exemplo o índice temático em `www.tst.jus.br/documents/d/guest/indice-tematico-irrs-...`) ou página própria.
- O "Livro de Precedentes Trabalhistas" do TST é compilação temática. Serve para conferência, não como fonte do texto.

## Decisões fixadas neste brief

1. **Órgão das OJs** (segmento do identificador): `SDI1` (SBDI-1), `SDI1T` (SBDI-1 transitória), `SDI2` (SBDI-2), `SDC` e `PLENO` (Tribunal Pleno). O rótulo da fonte é convertido por tabela fixa no módulo, e o literal vai para `campos_fonte_json`. Rótulo fora da tabela vira `QUEBRA_COLETA`, sem adivinhar.
2. **Súmula convertida de OJ:** se a fonte disser "ex-OJ 372 da SBDI-1" ou algo parecido, o literal fica em `campos_fonte_json`. A ligação entre os dois enunciados fica para brief próprio.
3. **Súmula com itens (I, II, III):** o enunciado é o texto inteiro, com todos os itens e as quebras de linha da fonte. Não se divide em itens.
4. **Nota de redação, histórico e "nova redação" com data:** em `campos_fonte_json`, fora do enunciado. A marca de situação no fim do enunciado segue a regra do brief 009: sai do texto e vai para `marca_no_texto`.
5. **Preferência das fontes** pela regra do `AGENTS`: estruturado, depois página, depois PDF. Se página e PDF divergirem num mesmo item, parar e mostrar os dois.

## Escopo

Criar:

- `src/claw_precedentes/fontes/tst_sumulas.py`
- `src/claw_precedentes/fontes/tst_orientacoes_jurisprudenciais.py`
- `src/claw_precedentes/fontes/tst_precedentes_normativos.py`
- `src/claw_precedentes/fontes/tst_repetitivos.py`
- módulo de apoio comum, se a estrutura das páginas for a mesma
- fixtures sintéticas em `tests/fixtures/tst/` e testes em `tests/fontes/`
- `docs/execucao/execucao_brief_010.md`

Alterar:

- `cli.py`: `coletar tst-sumulas`, `tst-ojs`, `tst-precedentes-normativos` e `tst-repetitivos`, cada um com `--inspecionar`;
- `vocabularios/conversao_especie.json`: entradas TST para `PRECEDENTE_NORMATIVO`, `IAC` e `IRDR`, com `precedent_hierarchy` nulo e motivo "nível inexistente na escala do pandora_96";
- `vocabularios/conversao_situacao.json`: família `TST`.

## Fora do escopo

- Ligação entre súmula e OJ de origem, e entre IRR e súmula.
- Teses de IRDR e IAC dos TRTs: entram com os tribunais regionais.

## Especificação

Igual ao brief 009, itens 1 a 7, com estes acréscimos:

1. **Completude por órgão:** total lido comparado com o total informado, separado por órgão. O salto de OJ é registrado com `orgao`.
2. **Situação:** os literais da fonte ("cancelada", "convertida", "nova redação", "atualizada" e outros) vão para o relatório com a conversão proposta. "Convertida em súmula" tem conversão proposta `superado`, e o dono decide na fase 1.
3. **IRR:** o texto é a tese firmada (`TESE`); sem tese, a questão afetada (`QUESTAO`). É a mesma regra dos temas do STJ.

## Quando parar e perguntar ao dono

- Rótulo de órgão fora da tabela fixa.
- Total lido diferente do total informado.
- Divergência de texto entre página e PDF.
- Qualquer bloqueio ou desafio anti-robô: o tipo fica `SEM_COLETA_AUTOMATICA` e os demais seguem.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, só com fixtures sintéticas e sem rede.
2. Para cada tipo, testes com fixtures: contagens, segunda execução sem gravação, texto igual ao esperado e situação literal preservada.
3. Teste: a mesma OJ de número 1 em `SDI1` e em `SDI2` gera dois identificadores.
4. **Coleta real:** contagens por tipo e por órgão, total informado e lido, saltos, literais de situação e três textos por tipo comparados com a fonte.
5. Segunda coleta real de cada tipo com 0 enunciados, 0 versões, 0 eventos e 0 saltos novos.
6. Fechamento pelo `scripts/fechar_tarefa.sh`: código, depois documentos (brief, relatório, `CONTEXT` e `ESTADO_ATUAL`).

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. A fase 1 cobre os quatro tipos (e IAC/IRDR, se existirem) e espera o OK do dono.

## Recomendação de execução

**Claude Opus 5.5.** São muitos tipos e uma numeração por órgão, que testa o identificador pela primeira vez com dado real.
