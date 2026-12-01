# Contrato de exportação canônica — versão 1.0

**Data:** 2026-12-01 · **Brief:** 029 · **Código:** `src/claw_precedentes/exportacao.py`

Este contrato vale para qualquer consumidor. Mudança de campo gera versão nova, e a anterior continua disponível até o consumidor migrar (plano, seção 14.1).

## Formato

- **Arquivo:** JSON Lines, um enunciado por linha, em UTF-8 e em ordem de `external_id`.
- **Comando:** `exportar canonico`.
- **Saída:** `dados/exportacoes/canonico_<AAAAMMDD-HHMMSS>.jsonl`.
- **Registro:** cada exportação grava uma linha na tabela `entrega` (consumidor `canonico`), com as contagens, as perdas por campo e o sha256 do arquivo.
- **Banco:** a exportação só lê. A única escrita é a linha de `entrega`.

## Campos de cada linha

| Campo | Conteúdo |
|---|---|
| `contrato_versao` | `"1.0"` |
| `external_id` | identificador estável (`docs/contrato_identificador_v1.md`) |
| `court_name`, `especie`, `orgao`, `numero` | partes do identificador |
| `document_title` | título montado sem IA (por exemplo "Súmula 479 do STJ") |
| `texto`, `texto_tipo`, `sha256_texto` | texto vigente, idêntico ao TXT guardado; `null` quando a fonte mostra o enunciado sem texto |
| `versoes` | histórico de versões de texto válidas (`versao_id`, `criado_em`, `texto_tipo`, `sha256_texto`, `caminho_txt`, `captura_id`), da mais antiga à vigente |
| `situacao` | `literal` (como a fonte publica), `convertida` (`precedent_status` por tabela fixa, ou `null`) e `data` (do último evento de coleta ou de mudança de situação) |
| `campos_fonte` | campos literais da fonte na versão vigente |
| `origem` | `fonte_id`, `url`, `capturado_em` e `sha256_bytes` da captura da versão vigente |
| `nivel_certificacao` | nível de certificação (hoje `CERTIFICADO_COM_RESSALVAS` para tudo o que é coletado) |
| `pandora` | `legal_case_type`, `precedent_hierarchy` e `motivo` (quando algum é `null`), pela tabela `conversao_especie` |
| `perdas` | lista de `{campo, motivo}` para o que não tem valor: `legal_case_type`, `precedent_hierarchy`, `precedent_status`, `main_text` |
| `eventos` | manifesto de todos os eventos do enunciado (`id`, `criado_em`, `tipo`, `fonte_id`, `captura_id`, `dados`), em ordem |

## Regras

1. **Versões com erro de extração.** Versões marcadas com evento `REVISAO_HUMANA`, motivo "erro de extração corrigido", ficam fora de `texto` e de `versoes`. O evento continua no manifesto.
2. **Nada é deduzido.** Situação convertida, tipo de ato e nível vêm só das tabelas fixas. Quando não há valor, o campo vai `null` e a perda vai em `perdas`.
3. **Exemplo:** `tests/fixtures/exportacao/exemplo_canonico.json`, com dados inventados. O teste `test_exemplo_do_contrato_tem_as_mesmas_chaves` garante que o código e o exemplo têm as mesmas chaves.

## Exportação para o `pandora_96`

- **Comando:** `exportar pandora-96`.
- **Saída:** `dados/exportacoes/pandora_96_<data>/raw/legal_case/<external_id>_v<versao_id>.txt`, mais um `manifesto.json`.
- **Formato:** um TXT por versão de texto (plano, anexo A).
- **Cabeçalho YAML:** cada valor em forma de escalar JSON, que é YAML válido. Só vão os campos que têm valor:
  - `court_name`, `legal_case_type`, `document_title`, `precedent_hierarchy`;
  - `external_id`, `external_source` (`claw_precedentes`), `source_url`;
  - na versão vigente, `precedent_status`, `precedent_status_source` e `precedent_status_date`;
  - `binding_thesis_text` (texto `TESE`) ou `case_summary` (texto `EMENTA`);
  - `source_metadata` (contrato, nível de certificação, versão, captura, perdas).
- **Campos que não vão no cabeçalho:** `document_category`, `validation` e `document_id`.
- **Corpo:** o texto da versão.
- **Fora da exportação:** enunciado sem `legal_case_type` (o `pandora_96` recusaria) e enunciado sem texto. Os dois ficam contados no manifesto e em `entrega`.
- **Escrita no `pandora_96`:** nenhuma. A importação é feita pelo próprio `pandora_96`, depois dos briefs 080 a 086 dele (plano, seção 14.3).
