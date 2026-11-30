# Execução do brief 008 — súmulas do STJ pelo PDF oficial de enunciados

Data: 2026-11-30. Resultado: **GATE VERDE (180 testes)**. As 676 súmulas do STJ foram
coletadas pelo PDF. A segunda coleta real gravou **0 enunciados, 0 versões, 0 eventos e 0
saltos novos**.

## Fase 1 — a fonte

- **PDF:** `https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf`.
- **Resposta:** HTTP 200, `application/pdf`, 417.628 bytes, sem desafio anti-robô.
- **`robots.txt` do domínio:** 404 (não existe).
- **SHA-256:** `285883a43a2c71356668162f799f0c90ca2870dfbf71a33220fdb11ff67d0c3d`.
- **Datas:** `Last-Modified` 05/12/2025 e metadados do PDF com data de 05/12/2025.
- **Páginas:** 93, todas com camada de texto (`pypdf` 7.2.0). Não precisa de OCR.
- **Numeração:** 676 súmulas, da 1 à 676, sem salto, em ordem decrescente. Bate com o
  total de "676 súmulas" citado no brief 007.
- **Canceladas:** estão no PDF, marcadas no rótulo: 29 `(SÚMULA CANCELADA)`, 5
  `(SÚMULA ALTERADA)` e 1 `(SÚMULA REVOGADA)`. As outras 641 não têm marca.
- **Elemento repetido em todas as páginas:** só a última linha,
  `scon.stj.jus.br/SCON/sumstj/<n>`, com `<n>` igual ao número da página nas 93.
- **Súmula que atravessa página:** nenhuma no PDF real. O caso está coberto pelo PDF
  sintético.

## Decisões do dono (fase 1)

1. Cortar os espaços e quebras de linha entre o enunciado e o parêntese do órgão. No
   PDF: `' '` 523 vezes, `'\n'` 90 vezes e `'  '` 57 vezes.
2. `SÚMULA ALTERADA` → `alterado` e `SÚMULA REVOGADA` → `cancelado`. O literal segue o
   rótulo, mesmo quando a nota diz "SÚMULA REVISADA" (súmulas 545 e 630).
3. O título da página 1 ("Enunciados das\nSúmulas do STJ") fica. Ele cai no campo
   **`texto_apos_parenteses` da súmula 671**, que vale exatamente
   `"\nEnunciados das\nSúmulas do STJ"`. Nenhum enunciado é afetado.

## Regra de texto `pdf_pypdf_v1` (fixa, igual para todas as súmulas)

1. **Extração:** texto de cada página pelo `pypdf` 7.2.0, na ordem. Uma página sem texto
   para a coleta (`PdfSemTexto`).
2. **Rodapé:** de cada página sai a última linha, desde que seja exatamente
   `scon.stj.jus.br/SCON/sumstj/<número da página>`. Se alguma página não tiver esse
   rodapé, a coleta para com `FonteInvalida`. **É o único elemento removido.**
3. **Junção:** as páginas são juntadas com `\n`.
4. **Rótulo:** é a linha `●SÚMULA <n>[ (SÚMULA <MARCA>)] VEJA MAIS`. Se alguma linha começar
   com `●` fora desse padrão, a coleta para com `FonteInvalida`.
5. **Enunciado:** vai da linha seguinte ao rótulo até o **primeiro** parêntese que começa
   com, opcionalmente, `SÚMULA <n>, ` e depois um destes órgãos: `CORTE ESPECIAL`,
   `PRIMEIRA SEÇÃO`, `SEGUNDA SEÇÃO` ou `TERCEIRA SEÇÃO`, seguido de vírgula.
   - Os espaços e quebras de linha antes desse parêntese saem (decisão 1).
   - Dentro do texto nada muda: quebras de linha, espaços duplos e hifenização ficam como
     no PDF.
   - Sem esse parêntese, o item vira `QUEBRA_COLETA`.
6. **Método registrado:** em `campos_fonte_json`, `metodo_texto = "pdf_pypdf_v1"` e
   `versao_pypdf = "7.2.0"`. A dependência fica fixa em `pypdf==7.2.0`.

**Campos literais em `campos_fonte_json`:**

| Campo | Conteúdo |
|---|---|
| `rotulo` | a linha do rótulo |
| `marca` | a marca do rótulo, quando houver |
| `parenteses` | o parêntese inteiro |
| `orgao` | o órgão julgador, como está, inclusive com quebra de linha |
| `julgado em` | a data de julgamento, ou nulo quando o parêntese não tem "julgado em" |
| `publicacao` | o resto do parêntese |
| `texto_apos_parenteses` | as notas de cancelamento, alteração e redação anterior |
| `pagina` | a página do PDF |

**Situação:**
- **Literal:** a marca do rótulo; sem marca, `Em vigor (PDF de enunciados)`.
- **Conversão (`conversao_situacao.json`, versão 1.2):** `vigente`, `cancelado`,
  `alterado` e `cancelado`, nessa ordem dos literais.

**Saltos:**
- **Explicação gravada:** `não aparece no PDF de enunciados em <data>`.
- **Sem repetição:** um número que já tem salto com essa explicação, sem contar a data,
  não é gravado de novo.

## O que foi feito

| Arquivo | Mudança |
|---|---|
| `src/claw_precedentes/extracao_pdf.py` (novo) | `textos_das_paginas`, `versao_pypdf` e `PdfSemTexto`; reaproveitável por outras fontes em PDF |
| `src/claw_precedentes/fontes/stj_sumulas_pdf.py` (novo) | `remover_rodapes`, `ler_itens`, `situacao_de`, `registrar_saltos`, `coletar` e `inspecionar` |
| `src/claw_precedentes/registro.py` | recebe `registrar_rejeicao` (evento de erro sem repetição: mesmo tipo, fonte, posição e SHA-256 do item); `campos` passa a aceitar valores não textuais (página, nulos) |
| `src/claw_precedentes/fontes/stj_precedentes_qualificados.py` | usa `registrar_rejeicao`; comportamento igual, testes da fonte de temas passando |
| `src/claw_precedentes/cli.py` | `coletar stj-sumulas-pdf [--inspecionar]` |
| `src/claw_precedentes/vocabularios/conversao_situacao.json` | 4 literais novos; versão 1.2 |
| `pyproject.toml` e `uv.lock` | `pypdf==7.2.0` |

- **Posição dos eventos de erro no PDF:** é o número da súmula no rótulo, não a ordem no
  arquivo. Súmula nova entra no topo e deslocaria todas.
- **`DUPLICIDADE`:** guarda a página mantida e a descartada.
- **`QUEBRA_COLETA`:** guarda o trecho bruto do item.

### Arquivo fora do escopo

`tests/vocabulario/test_vocabulario.py`: o teste do brief 006 exigia exatamente 26
literais na família STJ. Com os 4 novos, passou a exigir 30. Foi uma linha, apontada na
fase 2.

## Testes

- **`tests/fixtures/stj_sumulas_pdf/`:** `gerador.py` monta o PDF sintético (Helvetica com
  `/ToUnicode`, um `Tj` por linha) a partir de `paginas.json`, com textos inventados na
  diagramação do PDF real. O PDF sintético tem:
  - 3 páginas, súmulas 5, 4, 2 e 1, com salto no 3;
  - enunciado de duas linhas com espaço duplo e `&`;
  - súmula alterada com segundo parêntese na nota;
  - súmula cancelada que atravessa da página 2 para a 3, com parêntese sem "julgado em";
  - súmula revogada com parêntese dentro do enunciado e órgão quebrado em duas linhas;
  - título na página 1 e rodapé em todas.
- **`tests/test_extracao_pdf.py`:** texto igual ao das linhas geradas; página sem texto;
  versão do `pypdf`.
- **`tests/fontes/test_stj_sumulas_pdf.py`:**
  - 4 enunciados, 4 versões, 4 `COLETA` e 1 salto, e nada na segunda execução;
  - TXT byte a byte igual ao texto inventado (inclusive o que atravessa página);
  - campos literais e situação pelo rótulo com a conversão;
  - salto gravado uma vez em duas execuções;
  - texto mudado → `NOVA_VERSAO_TEXTO`; marca retirada → `MUDANCA_SITUACAO`;
  - item sem parêntese → `QUEBRA_COLETA` uma vez em duas execuções;
  - súmula repetida → `DUPLICIDADE`;
  - rodapé ausente ou rótulo fora do padrão param sem gravar;
  - desafio anti-robô → `AcessoBloqueado` "fonte pulada", com um único acesso;
  - `--inspecionar` não grava.

```
180 passed in 1.33s
GATE VERDE
```

## Coleta real (2026-11-30)

### `--inspecionar`

| Item | Valor |
|---|---|
| páginas | 93 |
| itens | 676 |
| números distintos | 676 |
| maior número | 676 |
| números ausentes | nenhum |
| rejeições | nenhuma |
| marcas | `Em vigor (PDF de enunciados)` 641; `SÚMULA CANCELADA` 29; `SÚMULA ALTERADA` 5; `SÚMULA REVOGADA` 1 |

Antes do primeiro rótulo há só 7 linhas com um espaço (`' \n \n \n \n \n \n \n'`), fora de
qualquer enunciado.

### Contagens das coletas

| Momento | Enunciados | Versões | Eventos | Saltos |
|---|---|---|---|---|
| antes (só temas) | 2.363 | 2.363 | 2.549 | 0 |
| depois da 1ª (`20261130-183518-a5ca41c8`) | 3.039 | 3.039 | 3.225 | 0 |
| depois da 2ª (`20261130-183523-67c32386`) | 3.039 | 3.039 | **3.225** | **0** |

| Contagem | 1ª coleta | 2ª coleta |
|---|---|---|
| súmulas lidas | 676 | 676 |
| maior número | 676 | 676 |
| enunciados novos | 676 | **0** |
| versões novas | 676 | **0** |
| mudanças de situação | 0 | 0 |
| saltos novos | 0 | **0** |
| itens com erro | 0 | 0 |
| eventos de erro novos | 0 | **0** |

### Literais de situação

| Literal | Súmulas | `precedent_status` |
|---|---|---|
| Em vigor (PDF de enunciados) | 641 | vigente |
| SÚMULA CANCELADA | 29 (603, 528, 512, 497, 470, 469, 421, 418, 408, 366, 348, 343, 321, 276, 263, 256, 230, 222, 217, 212, 183, 174, 157, 152, 142, 94, 91, 68, 61) | cancelado |
| SÚMULA ALTERADA | 5 (630, 545, 323, 309, 203) | alterado |
| SÚMULA REVOGADA | 1 (357) | cancelado |

### Saltos

Nenhum. O PDF traz todos os números de 1 a 676.

### Três enunciados reais

**Limite da conferência:** a comparação "com o que o PDF mostra na tela" não foi feita
por imagem. O leitor de PDF desta máquina precisa do `pdftoppm` (poppler), que não está
instalado, e não instalei. A comparação abaixo é entre o TXT gravado e a camada de texto
da página, lida com `pypdf`. A conferência visual fica para o dono (pendência 1).

**Súmula 669** (página 2). Na página:
```
●SÚMULA 669 VEJA MAIS
O fornecimento de bebida alcoólica a criança ou adolescente, após o advento da Lei n. 13.106, de 17
de março de 2015, configura o crime previsto no art. 243 do ECA. (TERCEIRA SEÇÃO, julgado em
12/6/2024, DJe de 17/6/2024)
```
- **TXT** (`textos/STJ/SUMULA/669/aab292e51c03.txt`): `'O fornecimento de bebida alcoólica a criança ou adolescente, após o advento da Lei n. 13.106, de 17\nde março de 2015, configura o crime previsto no art. 243 do ECA.'`

**Súmula 670** (página 2). No PDF são 5 linhas, até `12.015, de 2009. (TERCEIRA SEÇÃO, julgado
em 20/6/2024, DJe de 24/6/2024)`.
- **TXT** (`textos/STJ/SUMULA/670/efafbc7ee304.txt`): as mesmas 5 linhas, terminando em `…pela Lei n.\n12.015, de 2009.`

**Súmula 603** (página 11, cancelada).
- **Rótulo:** `●SÚMULA 603 (SÚMULA CANCELADA) VEJA MAIS`.
- **TXT** (`textos/STJ/SUMULA/603/76e590ca41f0.txt`): `'É vedado ao banco mutuante reter, em qualquer extensão, os salários,  vencimentos e/ou proventos\nde correntista para adimplir o mútuo (comum)  contraído, ainda que haja cláusula contratual\nautorizativa, excluído o  empréstimo garantido por margem salarial consignável, com desconto em\nfolha de pagamento, que possui regramento legal específico e admite a  retenção de percentual.'`
  Os espaços duplos são do PDF.
- **Parêntese:** `(SÚMULA 603, SEGUNDA SEÇÃO, julgado em  22/02/2018, DJe 26/02/2018)`.

## Pendências

1. **Conferência visual** dos três enunciados acima contra o PDF aberto num leitor
   (precisa de `pdftoppm`, ou que o dono abra o PDF).
2. **PDF antigo:** o arquivo está com data de 05/12/2025. Se o STJ publicar súmulas novas
   sem atualizar o PDF, a fonte não as verá. A conferência com a página de súmulas está
   bloqueada (brief 007) e depende do Pangea/BNP ou de pedido ao STJ.
3. **Troca de versão do `pypdf`:** outra versão pode extrair o texto de outro jeito e gerar
   versões novas sem mudança real. Por isso a versão está fixa. Uma atualização deve ser
   brief próprio, com comparação antes de coletar.
4. **Súmulas 545 e 630:** o rótulo diz ALTERADA e a nota diz REVISADA. O literal segue o
   rótulo (decisão 2), e a nota fica em `texto_apos_parenteses`.
