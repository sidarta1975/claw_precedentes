# Execução — correção do brief 006: eventos de linha rejeitada sem repetição

Data: 2026-11-30. Resultado: **GATE VERDE (160 testes)**. Coleta real: a segunda execução
gravou **0 enunciados, 0 versões e 0 eventos novos**.

## O que foi feito

### `fontes/stj_precedentes_qualificados.py`

- **Conteúdo da linha.** `Linha` passa a guardar os valores lidos. `Linha.impressao()` é o
  SHA-256 do JSON da linha:
  - linha legível: os campos, com nomes, e `sort_keys`;
  - linha com número errado de campos: a lista de valores.
- **Impressão no evento.** Todo evento `QUEBRA_COLETA` e `DUPLICIDADE` grava essa impressão
  em `dados_json.sha256_linha`.
- **Sem repetição.** Antes de gravar, `_rejeicao_ja_registrada` procura evento com o mesmo
  tipo, a mesma fonte, o mesmo `dados_json.linha` e o mesmo `dados_json.sha256_linha`. Se
  existe, não grava. Nada é alterado nem apagado (regra 5).
- **Nova contagem `eventos_erro_novos`.** `linhas_com_erro` continua contando todas as
  linhas rejeitadas da execução, e o relatório JSON continua listando todas.

### Outros arquivos

- **`cli.py`:** mostra também `eventos_erro_novos`.
- **`vocabularios/conversao_situacao.json`:** atualizado pelo dono (26 valores do STJ,
  versão 1.1). Não alterei, só acrescentei teste.

## Testes

- **Repetição:** uma segunda coleta com 2 linhas quebradas e 1 duplicada mantém 3 linhas com
  erro e grava 0 eventos novos. Todos os eventos têm `sha256_linha`.
- **Mesma linha, conteúdo novo:** gera evento novo.
- **Mesmo conteúdo, outro número de linha:** gera evento novo.
- **Impressão:** independe da ordem das colunas e muda quando um valor muda.
- **Situação do STJ:**
  - a tabela tem 26 entradas;
  - todo valor não nulo existe em `precedent_status` e é o que `converter_situacao`
    devolve;
  - "Cancelada" e "Cancelado" dão `cancelado`;
  - "Vinculada a Tema" está na tabela e dá `None`.

```
160 passed in 1.21s
GATE VERDE
```

## Coleta real (2026-11-30)

O `Temas.csv` foi o mesmo nas duas execuções: recurso `df29da13…`, SHA-256 `bc3a084a…`.

| Momento | Enunciados | Versões | Eventos | Capturas (linhas) |
|---|---|---|---|---|
| antes | 2.363 | 2.363 | 2.487 | 8 |
| depois da 1ª (`20261130-173032-c777dbf9`) | 2.363 | 2.363 | 2.549 | 12 |
| depois da 2ª (`20261130-173112-1373fd3b`) | 2.363 | 2.363 | **2.549** | 16 |

| Contagem | 1ª coleta | 2ª coleta |
|---|---|---|
| linhas lidas | 2.425 | 2.425 |
| enunciados novos | 0 | **0** |
| versões novas | 0 | **0** |
| mudanças de situação | 0 | 0 |
| linhas com erro | 62 | 62 |
| eventos de erro novos | 62 | **0** |

- **Por que a 1ª coleta ainda gravou 62 eventos.** Os 124 eventos de erro das execuções das
  17:12 e 17:13 não têm `sha256_linha`, porque foram gravados antes desta correção. Eles
  ficam no banco (só acréscimo). A 1ª coleta gravou os 62 já com impressão (20
  `QUEBRA_COLETA` + 42 `DUPLICIDADE`), e a partir daí nada se repete.
- **Capturas.** Cada execução acrescenta 4 linhas em `captura` (página do conjunto, duas
  páginas de recurso e CSV), como o brief 006 previu. Os arquivos não são gravados de novo:
  continuam 13 arquivos distintos.

## Pendências

1. **Linha com erro de sintaxe do CSV (`csv.Error`).** O leitor não entrega os valores
   dela, então a impressão é a de uma lista vazia. Duas linhas assim no mesmo número de
   linha, com conteúdos diferentes, seriam tratadas como iguais. Nenhuma linha assim
   existe no arquivo real (0 linhas quebradas).
2. **Os 124 eventos antigos sem `sha256_linha`** continuam no banco, como histórico das
   execuções anteriores à correção.
3. **`AGENTS_claw_precedentes.md`** está alterado no disco pelo dono (seção 7, fase 5) e
   não entrou neste fechamento.
