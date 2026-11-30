# Execução do brief 003 — vocabulários do pandora_96 e tabelas de conversão

Data: 2026-11-29. Resultado: GATE VERDE (66 testes).

## O que foi feito

- `src/claw_precedentes/vocabularios/`: `court_name`, `legal_case_type`,
  `precedent_hierarchy`, `legal_category_1`, `legal_category_2`, `precedent_status`
  copiados de `pandora_96/packs/sample/schemas/metadados_all.csv` (commit 910b69b2);
  `vinculantes.json` vazio, como `hierarquias_vinculantes.yaml`; `especie.json`
  (18 espécies, só OJ numera por órgão); `conversao_especie.json`;
  `conversao_situacao.json` (STJ ainda sem linhas); `ORIGEM.toml`.
- `src/claw_precedentes/vocabulario.py`: `carregar`, `Vocabulario.contem/exigir/
  disponivel_no_pandora`, `familia_do_tribunal`, `converter_especie`,
  `converter_situacao`, erro `ValorForaDoVocabulario`.
- Testes em `tests/vocabulario/` e amostra `tests/fixtures/metadados_all_amostra.csv`.

## Desvio do brief

O brief previa marcar TNU, TRU1–6, TJMMG/TJMRS/TJMSP, `tese`, `enunciado` e os sete
valores de `precedent_status` como "ainda não disponíveis no pandora". No commit
atual do pandora_96 **todos já existem** (os briefs 080, 082 e 086 do pandora já
foram executados). Por isso todos ficaram `disponivel_no_pandora = true` e
`precedent_status` passou a ser copiado do próprio CSV. O campo continua no formato
para valores futuros.

## Pendências

- Tabela de situação do STJ: só depois de ver os valores reais da coluna `situacao`
  na primeira coleta (brief 006).
- Níveis pendentes de decisão do dono: súmula do TST, súmula do TRF, recurso especial
  sob relevância (ficam `null` com motivo).
