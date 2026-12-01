# Contrato do identificador estável — versão 1.1

**Versão 1.1 (2026-12-01, decisão do dono):** `ENUNCIADO` passa a numerar por órgão (`numera_por_orgao: true` em `especie.json` 1.1). Libera os enunciados de turmas recursais, de turmas de uniformização e as questões de ordem da TNU, que têm numeração própria por órgão. Nenhum identificador já gravado muda: até a 1.1 não havia `ENUNCIADO` no banco.

Todo enunciado coletado (súmula, tema, tese, orientação etc.) recebe um identificador
que **nunca muda**, mesmo quando o texto ou a situação mudam. É o valor gravado em
`external_id` e entregue aos projetos consumidores.

## Formato

| Caso | Formato | Exemplo |
|---|---|---|
| Espécie comum | `TRIBUNAL:ESPECIE:NUMERO` | `STJ:SUMULA:479` |
| Espécie numerada por órgão | `TRIBUNAL:ESPECIE:ORGAO:NUMERO` | `TST:OJ:SDI1:1`, `TNU:ENUNCIADO:QO:1` |
| Sem número | `TRIBUNAL:ESPECIE[:ORGAO]:SN-AAAAMMDD-xxxxxxxx` | `STJ:TESE:SN-20260903-ab12cd34` |

As partes são separadas por dois-pontos (`:`), que não aparece em nenhuma parte.

## Regras de cada parte

- **TRIBUNAL**: um código do vocabulário `court_name` do pandora_96 (`STJ`, `TRF6`,
  `TRT02`, `TRE-SP`, `TJMMG`...).
- **ESPECIE**: um código de `especie.json` (`SUMULA`, `SUMULA_VINCULANTE`, `TEMA_RG`,
  `TEMA_REPETITIVO`, `RESP_RELEVANCIA`, `IRDR`, `IAC`, `SIRDR`, `CONTROVERSIA`, `PUIL`,
  `ADI`, `ADC`, `ADO`, `ADPF`, `OJ`, `PRECEDENTE_NORMATIVO`, `ENUNCIADO`, `TESE`).
- **ORGAO**: só nas espécies marcadas `numera_por_orgao` (`OJ` e, desde a versão 1.1, `ENUNCIADO`). Maiúsculas,
  só letras e números, sem espaço nem acento: `SDI-1` vira `SDI1`. Proibido nas demais.
- **NUMERO**: só dígitos, sem pontos nem zeros à esquerda; pode terminar em uma letra.
  `1.234`, `01234` e `1234` viram `1234`; `12-A` vira `12A`.
- **Sem número**: `SN-` + data de publicação (`AAAAMMDD`) + `-` + os 8 primeiros
  caracteres hexadecimais do SHA-256 do texto padronizado da **primeira** redação.
  Redações posteriores não mudam o identificador.

## Garantias

- Ações diferentes com o mesmo número têm identificadores diferentes
  (`STF:ADI:1234` ≠ `STF:ADPF:1234`).
- OJs e enunciados de órgãos diferentes com o mesmo número têm identificadores diferentes
  (`TST:OJ:SDI1:1` ≠ `TST:OJ:SDI2:1`; `TJSP:ENUNCIADO:TURMAUNIF:1` ≠ `TJSP:ENUNCIADO:COLEGIOCIVEL:1`).
- O identificador pode ser lido de volta em suas partes sem tabela auxiliar.

## Mudança em relação ao plano v4

O plano mostrava `TST:OJ_SDI1:1`. A versão 1 usa um segmento próprio para o órgão
(`TST:OJ:SDI1:1`), para que a leitura não dependa de saber onde termina a espécie.

## Implementação

`src/claw_precedentes/identificador.py`: `formar`, `formar_sem_numero`, `ler`,
`normalizar_numero`. Valor fora das regras levanta `IdentificadorInvalido`, que informa
a parte que falhou.
