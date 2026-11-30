# Brief 003 — Vocabulários do pandora_96 e tabelas de conversão

**Projeto:** `claw_precedentes` · **Data:** 2026-11-28 · **Depende de:** brief 001

## Objetivo

Trazer para o projeto as listas fechadas do `pandora_96` (tribunais, tipos de ato, hierarquia, domínios, situações), as espécies de enunciado e as tabelas que convertem espécie em tipo de ato e hierarquia, e situação literal em situação da lista. Tudo em arquivo, com versão, data e um leitor que recusa valor fora das listas.

## Por que

O plano decidiu que o coletor fala a mesma língua do `pandora_96` (seção 7 do plano). Se os vocabulários ficassem espalhados no código, cada coletor novo poderia inventar um valor, e a exportação seria recusada na entrada do `pandora_96`, que rejeita o documento inteiro quando um valor está fora de lista fechada.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seções 7, 11.1 e anexo A
3. `~/github/pandora_96/packs/sample/schemas/metadados_all.csv` (só leitura)
4. `~/github/pandora_96/packs/sample/config/hierarquias_vinculantes.yaml` (só leitura)

## Escopo

Criar em `src/claw_precedentes/vocabularios/`:

- `court_name.json`
- `legal_case_type.json`
- `precedent_hierarchy.json`
- `legal_category_1.json`
- `legal_category_2.json`
- `precedent_status.json`
- `especie.json`
- `vinculantes.json`
- `conversao_especie.json`
- `conversao_situacao.json`
- `ORIGEM.toml`

Criar também:

- `src/claw_precedentes/vocabulario.py`
- `tests/test_vocabulario.py`

## Fora do escopo

- Alterar o `pandora_96`.
- Preencher a conversão de situações dos tribunais. As entradas do STJ vêm no brief 006, a partir dos valores reais.

## Especificação

1. **Formato de cada lista:**

   ```
   {"versao": "1.0", "origem": "...", "valores": [{"codigo": "...", "nome": "...", "disponivel_no_pandora": true}]}
   ```

2. **Listas copiadas do `metadados_all.csv`**, coluna `Allowed_Values`, na ordem em que aparecem lá: `court_name`, `legal_case_type`, `precedent_hierarchy`, `legal_category_1`, `legal_category_2`.
3. **Valores ainda não existentes no `pandora_96`** entram com `"disponivel_no_pandora": false`:
   - em `court_name`: `TNU`, `TRU1` a `TRU6`, `TJMMG`, `TJMRS` e `TJMSP` (brief 080 do `pandora_96`);
   - em `legal_case_type`: `tese` e `enunciado` (brief 086).

   A exportação para o `pandora_96` vai usar essa marca para reter o que ele ainda não aceita.
4. **`precedent_status.json`:** `vigente`, `afetado`, `suspenso`, `alterado`, `revisado`, `cancelado`, `superado`, todos com `disponivel_no_pandora: false` (brief 082).
5. **`especie.json`:** lista própria do coletor, usada no identificador estável: `SUMULA`, `SUMULA_VINCULANTE`, `TEMA_RG`, `TEMA_REPETITIVO`, `RESP_RELEVANCIA`, `IRDR`, `IAC`, `SIRDR`, `CONTROVERSIA`, `PUIL`, `ADI`, `ADC`, `ADO`, `ADPF`, `OJ`, `PRECEDENTE_NORMATIVO`, `ENUNCIADO`, `TESE`. Cada espécie tem o campo `numera_por_orgao` (`true` para `OJ`).
6. **`vinculantes.json`:** cópia da lista do `hierarquias_vinculantes.yaml`, hoje vazia. Com a lista vazia, `is_qualified_precedent` fica nulo, como no `pandora_96`.
7. **`conversao_especie.json`:** uma entrada por par (espécie, família de tribunal), com `legal_case_type` e `precedent_hierarchy`, ou `null` com o motivo da perda. Famílias de tribunal: `STF`, `STJ`, `TST`, `TSE`, `STM`, `TRF`, `TJ`, `TRT`, `TRE`, `TJM`, `TNU`, `TRU`. Entradas iniciais:

   | Espécie | Família | `legal_case_type` | `precedent_hierarchy` |
   |---|---|---|---|
   | `SUMULA_VINCULANTE` | `STF` | `sumula` | `2_Sumula_Vinculante_STF` |
   | `TEMA_RG` | `STF` | `tese` | `3_Repercussao_Geral_STF` |
   | `ADI`, `ADC`, `ADO`, `ADPF` | `STF` | `acordao` | `1_ADI_STF`, `1_ADC_STF`, `1_ADO_STF`, `1_ADPF_STF` |
   | `SUMULA` | `STF` | `sumula` | `6_Sumula_Persuasiva_STF` |
   | `TEMA_REPETITIVO` | `STJ` | `recurso_repetitivo` | `4_Recurso_Repetitivo_STJ` |
   | `IAC` | `STJ` | `tese` | `4_IAC_STJ` |
   | `SUMULA` | `STJ` | `sumula` | `6_Sumula_Persuasiva_STJ` |
   | `SIRDR`, `CONTROVERSIA`, `PUIL` | `STJ` | `null` | `null`, motivo "espécie sem nível na escala do dono" |
   | `RESP_RELEVANCIA` | `STJ` | `acordao` | `null`, motivo "nível pendente de decisão do dono (anexo B)" |
   | `TEMA_REPETITIVO` | `TST` | `recurso_repetitivo` | `4_Recurso_Repetitivo_TST` |
   | `OJ` | `TST` | `orientacao_jurisprudencial` | `6_OJ_TST` |
   | `SUMULA` | `TST` | `sumula` | `null`, motivo "nível pendente de decisão do dono (anexo B)" |
   | `IRDR`, `IAC` | `TJ`, `TRF`, `TRT`, `TJM` | `irdr` / `tese` | `5_IRDR_<família>` / `5_IAC_<família>` (TJM usa `TJME`) |
   | `SUMULA` | `TNU` | `sumula` | `9_Sumula_TNU` |
   | `SUMULA` | `TRU` | `sumula` | `10_Sumula_TRU` |
   | `SUMULA` | `TRF` | `sumula` | `null`, motivo "nível pendente de decisão do dono" |

   Enquanto `tese` não estiver no `pandora_96`, as linhas com `tese` herdam a marca `disponivel_no_pandora: false`.
8. **`conversao_situacao.json`:** estrutura `{"versao", "familias": {"STJ": {}}}`, com cada entrada `"texto literal": "codigo da lista"`. Começa vazia.
9. **`ORIGEM.toml`:** caminho e commit do `pandora_96` de onde as listas foram lidas, data da cópia, e a lista de valores marcados como não disponíveis, com o brief do `pandora_96` que vai criá-los.
10. **`vocabulario.py`:**
    - `carregar(nome: str) -> Vocabulario`;
    - `Vocabulario.contem(codigo) -> bool` e `Vocabulario.disponivel_no_pandora(codigo) -> bool`;
    - `converter_especie(especie: str, familia: str) -> Conversao`, que devolve tipo, hierarquia e motivo da perda;
    - `converter_situacao(familia: str, literal: str) -> str | None`;
    - `familia_do_tribunal(court_name: str) -> str`.

    Valor fora da lista levanta `ValorForaDoVocabulario`.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Teste: os valores de `court_name`, `legal_case_type` e `precedent_hierarchy` com `disponivel_no_pandora: true` são exatamente os do `metadados_all.csv` copiado para `tests/fixtures/metadados_all_amostra.csv`. Esse arquivo é cópia só das linhas desses três campos; é esquema, não dado.
3. Teste: todo valor citado em `conversao_especie.json` existe nas listas.
4. Teste: `converter_especie("PUIL", "STJ")` devolve hierarquia nula com motivo.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. Na fase 1, mostrar as listas extraídas do `metadados_all.csv` e a tabela de conversão completa para aprovação.

## Recomendação de execução

**Claude Opus 5.5.** As tabelas de conversão carregam decisão jurídica (art. 927 e escala do dono) e precisam de conferência cuidadosa.
