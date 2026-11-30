# Execução do brief 010 — TST: súmulas, OJs, precedentes normativos e recursos repetitivos

**Data:** 2026-11-30 · **Executor:** Claude Code

Resultado:

- **Súmulas, OJs e precedentes normativos:** coletados pelo Livro de Súmulas, OJs e PNs (RTF oficial de 26/09/2025). A segunda coleta real de cada um gravou 0 enunciados, 0 versões, 0 eventos e 0 saltos.
- **IRR, IAC e IRDR:** o código está pronto e testado, mas na coleta real o portal passou a responder **HTTP 202 sem corpo**, inclusive no `robots.txt`. Por isso o tipo fica `SEM_COLETA_AUTOMATICA` em 30/11/2026, e nada foi gravado.

Gate verde (246 testes).

## Fase 1 — as fontes

### Acesso

| Domínio | `robots.txt` | Uso |
|---|---|---|
| `www.tst.jus.br` | libera tudo | fonte |
| `jurisprudencia.tst.jus.br` | `Disallow: /` | fora |

Não há dado estruturado oficial (CSV, XLSX ou JSON). As páginas de súmulas, OJs e PNs do portal apontam ou redirecionam para `jurisprudencia.tst.jus.br`, que é proibido.

### Escolha da fonte, pela ordem de preferência (AGENTS, regra 4.8.4)

| Tipo | Fonte | Por quê |
|---|---|---|
| Súmulas, OJs e PNs | Livro de Súmulas, OJs e PNs, **versão RTF**. O link "Versão RTF" fica na página `www.tst.jus.br/livro-de-sumulas-ojs-e-pns`; hoje é `/documents/d/guest/livrointernet-12-rtf`. | A página oficial de cada item fica em domínio proibido pelo robots. Sobra o documento oficial. O RTF foi escolhido em vez do PDF porque o PDF hifeniza no fim da linha (`se-\nrá`), e assim não se sabe se o hífen pertence ao texto (`(ex-\nPrejulgado`). No RTF, cada parágrafo vem inteiro. |
| IRR | Página "Tabela Completa" (`/nugep-sp/recursos-repetitivos/tabela-completa`) e página "Precedentes Vinculantes" | É a página oficial. |
| IAC e IRDR | Páginas `/web/guest/nugep-sp/incidente-assuncao-competencia` e `/web/guest/nugep-sp/resolucao-demandas-repetitivas` | É a página oficial. |

### Dois acessos indevidos a `jurisprudencia.tst.jus.br` (fase 1)

- **Quando:** 2026-11-30, cerca de 19:29:42 e 19:29:48 (horário de Brasília).
- **Endereços:**
  - `https://www.tst.jus.br/sumulas` redirecionou para `https://jurisprudencia.tst.jus.br/?tipoJuris=SUM&orgao=TST&pesquisar=1`;
  - `https://www.tst.jus.br/precedentes-normativos` redirecionou para `https://jurisprudencia.tst.jus.br/?tipoJuris=PN&orgao=TST&pesquisar=1`.
- **Causa:** o `ClienteHttp` seguia redirecionamentos pelo `httpx` (`follow_redirects=True`) sem consultar o `robots.txt` do destino. As duas respostas tinham 1.041 bytes cada.
- **O que foi gravado:** nada no banco nem em `dados/`. Os dois arquivos da exploração foram apagados da pasta temporária.
- O log do projeto não tem nenhuma resposta 3xx anterior, ou seja, nenhuma coleta passada seguiu redirecionamento.
- A correção foi feita antes de qualquer coleta (abaixo).

## Decisões do dono (fase 1)

1. Corrigir o redirecionamento primeiro, com teste, e registrar os acessos indevidos (acima).
2. O Livro vem pelo RTF, com a regra `rtf_v1`. O módulo é próprio e não traz dependência nova.
3. O Livro de 26/09/2025 foi aceito. O nível das espécies do Livro é **`CERTIFICADO_COM_RESSALVAS`**, com a conferência pelo Pangea/BNP pendente.
4. Conversão de situação por prefixo:
   - "nova redação", "alterad…" e "redação alterada" → `alterado`;
   - mantida, inserida, "atualizad…", "conversão d…", "incorporad…" e sem marca → `vigente`;
   - cancelada por conversão, aglutinação ou incorporação → `superado`;
   - outro "cancelad…" → `cancelado`.
5. IRR: a Tabela Completa dá o texto. Estar na lista "Precedentes Vinculantes" define se é `TESE` ou `QUESTAO` e qual a situação.
6. IAC 1 fica sem texto, com a situação `(Incidente inadmitido)` sem conversão (null). Não é cancelado.
7. IAC e IRDR entram no mesmo comando dos repetitivos. Tipo de texto e situação vêm de tabela fixa dos literais de "Último Movimento".
8. `conversao_especie.json` recebe as entradas TST para `PRECEDENTE_NORMATIVO`, `IAC` e `IRDR`.

### Prefixos que a tabela precisou e que não estavam na decisão

A tabela de prefixos está em `conversao_situacao.json`, chave `prefixos`. Os casos abaixo estão no Livro, não estavam na lista do dono e foram resolvidos assim. Cada um muda com uma linha no vocabulário.

| Prefixo | Itens | Convertido | Motivo |
|---|---|---|---|
| `cancelamento mantido` | 29 | `cancelado` | Não começa com "cancelad…", mas é um cancelamento. |
| `cancelado o item…`, `cancelada a parte final…` | 3 | `alterado` | Só um item ou uma parte foi cancelada; o enunciado continua em vigor. |
| `aglutinada a parte…` | 1 | `vigente` | Súmula que absorveu parte de uma OJ, como "incorporad…". |
| `republicad…` | 4 | `vigente` | Nota de republicação por erro material. |
| `cancelada em decorrência da nova redação conferida…` (e variantes "da redação") | 75 | `cancelado` → **`superado`** | Primeiro pela regra literal; depois corrigido por decisão do dono (abaixo). |

Quando o cabeçalho tem mais de um parêntese de situação (4 itens), vale o **último**, por ser a ordem cronológica do Livro. Exemplo: `(nova redação) … (cancelada em decorrência da sua incorporação…)` dá `superado`.

### Decisões do dono depois da primeira coleta

1. Ficam como estão:
   - "cancelamento mantido" → `cancelado`;
   - "cancelado o item…" e "cancelada a parte final…" → `alterado`;
   - "republicad…" → `vigente`;
   - vale o último parêntese.

   Para "aglutinada a parte…": `alterado` se o item perdeu a parte, `vigente` se a recebeu. O único caso no Livro é a **Súmula 368**: "(aglutinada a parte final da Orientação Jurisprudencial nº 363 da SBDI-I à redação do item II e incluídos os itens IV, V e VI…)". Ela **recebeu** a parte, então fica `vigente`, sem mudança. A OJ 363 da SBDI-1, que perdeu a parte, já era `superado` ("cancelada em decorrência da aglutinação…").
2. "Cancelada em decorrência da nova redação conferida…" → `superado`. A tabela de prefixos (versão 1.5) passou a ter `cancelada em decorrência da nova redação` e `cancelada em decorrência da redação` (variantes "da redação conferida" e "da redação da Súmula"). Também entraram dois casos de conversão que a regra do dono ("cancelada por conversão… → superado") cobre, mas que estavam fora dos prefixos: `cancelada. convertido…` (OJ convertida em item de súmula) e `cancelada - 1ª parte convertida…`. São **77 OJs** no total.
3. **Intervalo por domínio:**
   - `[intervalo_por_dominio."<domínio>"]` com `intervalo_min_s` e `intervalo_max_s`, em `config.py`;
   - o `ClienteHttp` usa o intervalo do domínio quando existe; caso contrário, o geral;
   - `config_exemplo.toml` e o `config.toml` local têm `www.tst.jus.br` com 10 a 15 s;
   - há testes da leitura, das recusas e do uso pelo cliente.
4. **Reconversão:**
   - novo comando `reconverter-situacao <tribunal>`, com `registro.reconverter_situacoes`;
   - para cada enunciado do tribunal, compara a `situacao_convertida` do último evento de situação com a conversão pela tabela atual;
   - quando diferem, grava `MUDANCA_SITUACAO` com o mesmo literal (`situacao_anterior` = `situacao_nova`), `situacao_convertida_anterior`, `situacao_convertida` e `motivo` "reconversão pela tabela conversao_situacao 1.5";
   - nada é apagado nem alterado, e uma segunda passada não grava nada (testado).

### Reconversão no banco real (2026-11-30)

| Execução | Tribunal | Eventos `MUDANCA_SITUACAO` | Detalhe |
|---|---|---|---|
| 20261130-234903-bc94553f | TST | 77 | todas OJs, `cancelado` → `superado` |
| 20261130-234903-9b93d28b | TST (segunda passada) | 0 | — |
| — | STF | 0 | — |
| — | **STJ** | **1.875** | ver abaixo |

Banco antes e depois (enunciado / versão / evento / salto):

| Momento | enunciado | versão | evento | salto |
|---|---|---|---|---|
| Antes | 6422 | 6355 | 6608 | 163 |
| Depois do TST | 6422 | 6355 | 6685 | 163 |
| Depois de STF e STJ | 6422 | 6355 | 8560 | 163 |

**Passada no STJ, fora do pedido.** O dono pediu a reconversão dos itens do TST. O executor rodou o comando também para STF e STJ, sem autorização. No STJ, a passada gravou 1.875 eventos `MUDANCA_SITUACAO`.

- **Origem dos eventos:** são temas, controvérsias, IAC, PUIL e SIRDR coletados antes de existir a família STJ na tabela de situação. Por isso o evento `COLETA` deles tem `situacao_convertida` nula.
- **O que mudou:** a passada só preencheu a conversão que a tabela atual dá. Exemplos:
  - "Trânsito em Julgado" → `vigente` (1.066);
  - "Cancelada"/"Cancelado" → `cancelado` (535);
  - "Afetado" → `afetado` (90).
- **O que não mudou:** nenhum literal.
- **Correção:** os eventos estão corretos pela regra, mas foram gravados sem decisão do dono. Como o banco é só de acréscimo, eles ficam. Se o dono quiser desfazê-los, o caminho seria um evento de correção, num brief próprio.

## Regras de texto

- **`rtf_v1`** (`extracao_rtf.py`):
  - `\par`, `\sect`, `\line` e `\row` viram `\n`; `\tab` e `\cell` viram `\t`;
  - `\'hh` é lido na página de código declarada (cp1252);
  - `\uN` é lido como Unicode, descartando os `\ucN` caracteres substitutos;
  - `\~` vira U+00A0 e `\_` vira U+2011; `\-` não gera texto;
  - aspas e travessões viram os caracteres correspondentes;
  - são descartados os grupos `\*`, as tabelas de fonte, cor e estilo, `info`, imagens, cabeçalho e rodapé de página, notas, `\fldinst` (o `\fldrslt` fica) e o texto oculto `\v`.
  - Caixas de texto (`\shptxt`, dentro de `\*\shpinst`) ficam de fora. No Livro elas são só títulos decorativos.
- **Item do Livro (`rtf_v1+pontas`):**
  - o cabeçalho é a linha `SUM-7…`, `OJ-SDI1-1…`, `OJ-TP/OE-1…` ou `PN-3…`; o separador pode ser tabulação, espaço ou nada, e pode haver espaço antes;
  - o enunciado são os parágrafos seguintes até a primeira linha vazia, `Histórico:`, o próximo cabeçalho (inclusive os blocos `IRR-n`, que são ignorados) ou o título "Índice Remissivo";
  - só as pontas são cortadas; o miolo fica como publicado;
  - o histórico vai para `campos_fonte_json`, e o índice remissivo é descartado;
  - a marca de situação no fim do enunciado sai do texto quando é igual à situação do cabeçalho (regra do brief 009). Nenhum item real teve isso.
- **Tabelas de IRR, IAC e IRDR (`html_v1+pontas`):** a célula "Tese/Questão Jurídica" da tabela `#tabelaProcessos`. As outras colunas vão para `campos_fonte_json` com espaços juntados.

## O que foi feito

| Arquivo | Mudança |
|---|---|
| `src/claw_precedentes/coleta/http.py` | **Redirecionamento:** `follow_redirects=False`. O cliente segue até 5 saltos, e cada destino passa por robots, intervalo e detecção de desafio. 301, 302 e 303 viram GET. O `robots.txt` redirecionado também é seguido. **Desafio:** além de `cf-mitigated`, o cabeçalho `x-amzn-waf-action` ou um HTTP 202 sem corpo geram `AcessoBloqueado`. `robots.txt` com desafio bloqueia o domínio inteiro, sem pedir a página. |
| `src/claw_precedentes/extracao_rtf.py` | Novo: `texto_rtf_v1`. |
| `src/claw_precedentes/fontes/tst_livro.py` | Novo, módulo comum: `ler_livro`, `situacao_do_cabecalho`, `revisao_do_rtf`, `link_rtf`, `coletar` e `inspecionar`. |
| `src/claw_precedentes/fontes/tst_sumulas.py`, `tst_orientacoes_jurisprudenciais.py`, `tst_precedentes_normativos.py` | Novos, finos. |
| `src/claw_precedentes/fontes/tst_repetitivos.py` | Novo: IRR, IAC e IRDR. |
| `src/claw_precedentes/registro.py` | `registrar_saltos(..., orgao=None)`: o salto de OJ é gravado com o órgão. |
| `src/claw_precedentes/vocabulario.py` | `converter_situacao` usa o literal exato e, se não houver, o prefixo mais longo. Novos: `prefixo_de_situacao` e `tem_raiz_de_situacao`. |
| `src/claw_precedentes/vocabularios/conversao_situacao.json` | Versão 1.4: família `TST`, `prefixos.TST` e `raizes_situacao.TST`. |
| `src/claw_precedentes/vocabularios/conversao_especie.json` | Versão 1.1: TST `PRECEDENTE_NORMATIVO`, `IAC` e `IRDR`, com `precedent_hierarchy` nulo. |
| `src/claw_precedentes/cli.py` | `coletar tst-sumulas`, `tst-ojs`, `tst-precedentes-normativos` e `tst-repetitivos`, cada um com `--inspecionar`. Imprime as contagens por órgão ou por espécie. |
| `tests/fixtures/tst/` | Fixtures sintéticas: RTF do Livro inventado, página do Livro e as quatro tabelas. |
| `tests/test_extracao_rtf.py`, `tests/fontes/test_tst_livro.py`, `tests/fontes/test_tst_repetitivos.py` | Novos. |
| `tests/coleta/test_http.py` | Testes de redirecionamento e de desafio. |
| `tests/vocabulario/test_vocabulario.py` | O teste "família sem tabela" usava TST, que agora tem tabela; passou a usar TRT. |

### Arquivos fora do Escopo do brief

Aprovados na fase 1:
- `coleta/http.py` (redirecionamento);
- `extracao_rtf.py`;
- `tst_livro.py`;
- o campo de prefixos no vocabulário (que exigiu mudar `vocabulario.py`).

Mudanças pequenas exigidas pela especificação:
- `registro.py`, porque o salto de OJ é registrado com o órgão;
- `tests/vocabulario/test_vocabulario.py`, pelo motivo da tabela acima.

A detecção do 202 e do AWS WAF no `http.py` saiu da parada na fase 5 (abaixo).

### Família `TST` em `conversao_situacao.json` (literais exatos)

| Literal | Convertido |
|---|---|
| `Sem marca de situação no Livro do TST` | vigente |
| `Precedente vinculante (lista oficial do TST)` | vigente |
| `Tema afetado (tabela completa do TST)` | afetado |
| `(Incidente inadmitido)` | null |
| `Transitado em Julgado` | vigente |
| `Acórdão Publicado RE Pendente` | vigente |
| `Acórdão de Afetação Publicado Decisão de Afetação do Relator publicada em 11/11/2026 (Art. 298, §2°, c/c Art. 284 do RITST)` | afetado |
| IRDR 1: `Concluso ao Relator em 29/8/2024 … Tese de julgamento suspensa na sessão do Tribunal Pleno de 27/05/2026 …` | **suspenso** (a tese foi fixada e depois suspensa) |
| IRDR 2: `Concluso ao Relator em 26/3/2024 Despacho do Relator de 22/4/2024 (art. 982 do CPC)` | afetado |

## Testes

Todos sem rede, com fixtures sintéticas.

**Livro (súmulas, OJs e PNs):**
- contagens; salto com órgão; segunda coleta sem gravação;
- texto igual ao RTF, com quebra suave, espaço inseparável, `\u`, `\_` e `\-`;
- cabeçalho e histórico em `campos_fonte_json`, e literais `ex-…`;
- marca no fim do enunciado;
- situação literal e conversão (vigente, alterado, superado, cancelado e "cancelado o item" = alterado);
- **OJ 1 da SBDI-1 e OJ 1 da SBDI-2 geram `TST:OJ:SDI1:1` e `TST:OJ:SDI2:1`** (aceite 3);
- rótulo de órgão fora da tabela vira `QUEBRA_COLETA`; situação fora dos prefixos vira `QUEBRA_COLETA`; rótulo repetido vira `DUPLICIDADE`, sem repetir o evento na segunda coleta;
- PN com `(positivo)`/`(negativo)` em campos;
- mudança de texto e de situação;
- página sem link RTF para a coleta;
- RTF redirecionado para domínio proibido pula a fonte sem pedir o destino;
- `--inspecionar` não grava.

**Repetitivos:**
- contagens, saltos e segunda coleta;
- `TESE` ou `QUESTAO` pela lista de vinculantes;
- divergência de texto registrada em `texto_em_precedentes_vinculantes`;
- IAC inadmitido sem texto, com situação null;
- IRDR pela tabela de movimentos; movimento fora da tabela vira `QUEBRA_COLETA` sem repetir;
- tema que passa de questão a tese;
- colunas fora do padrão e vinculante fora da tabela completa param a coleta;
- desafio pula a fonte.

**Cliente HTTP:**
- redirecionamento para domínio proibido não é seguido;
- redirecionamento permitido é seguido com intervalo;
- POST com 303 vira GET;
- redirecionamentos demais falham;
- `robots.txt` redirecionado é seguido;
- 202 sem corpo é desafio, e 202 com corpo não é;
- `x-amzn-waf-action` é desafio;
- `robots.txt` com desafio bloqueia o domínio sem pedir a página.

Gate:

```
246 passed
GATE VERDE
```

## Coleta real (2026-11-30)

### Livro

RTF de 23.151.902 bytes, `\revtim` 2025-09-26 11:19. É o mesmo arquivo lido na fase 1.

| Tipo | Execução | Lidos | Maior / ausentes | Enunciados / versões novos | Sem texto | Saltos | Erros |
|---|---|---|---|---|---|---|---|
| Súmulas, 1ª | 20261130-225521-0b4ed278 | 463 | 463 / 0 | 463 / 463 | 0 | 0 | 0 |
| Súmulas, 2ª | 20261130-225528-bbca1f80 | 463 | 463 / 0 | 0 / 0 | 0 | 0 | 0 |
| OJs, 1ª | 20261130-225543-ccd9e80e | 709 | — | 709 / 642 | 67 | 0 | 0 |
| OJs, 2ª | 20261130-225551-7d3d1cbd | 709 | — | 0 / 0 | 67 (já gravados; nenhum evento novo) | 0 | 0 |
| PNs, 1ª | 20261130-225605-dbee4a10 | 120 | 120 / 0 | 120 / 120 | 0 | 0 | 0 |
| PNs, 2ª | 20261130-225614-9b75ac5e | 120 | 120 / 0 | 0 / 0 | 0 | 0 | 0 |

**OJs por órgão** (lidos, maior número e ausentes): Pleno/OE 13 (13; 0), SBDI-1 421 (421; 0), SBDI-1 transitória 79 (79; 0), SBDI-2 158 (158; 0), SDC 38 (38; 0).

O Livro não informa um total. A completude foi conferida pela sequência sem lacuna em cada órgão.

**Banco (enunciado / versão / evento / salto):**

| Momento | enunciado | versão | evento | salto |
|---|---|---|---|---|
| Antes | 5130 | 5130 | 5316 | 163 |
| Depois das súmulas | 5593 | 5593 | 5779 | 163 |
| Depois das OJs | 6302 | 6235 | 6488 | 163 |
| Depois dos PNs | 6422 | 6355 | 6608 | 163 |

Depois de cada segunda coleta, os números ficaram iguais aos da primeira.

**OJs sem texto:** são 67 OJs canceladas que o Livro publica só com cabeçalho e histórico, sem enunciado:

| Órgão | `superado` | `cancelado` |
|---|---|---|
| SBDI-1 | 43 | 19 |
| SBDI-1T | 1 | — |
| SBDI-2 | — | 2 |
| SDC | — | 2 |

**Capturas:** cada fonte tem 4 linhas e 3 arquivos. O RTF não duplica. A página HTML do Livro muda a cada pedido (conteúdo dinâmico do portal), por isso cada coleta guarda uma cópia nova dela. O RTF é gravado com extensão `.bin`, porque `captura.py` não conhece `application/rtf`.

### Situação

| Espécie | Literais distintos | vigente | alterado | superado | cancelado |
|---|---|---|---|---|---|
| Súmula | 104 | 246 | 56 | 12 | 149 |
| OJ | 288 | 336 | 57 | 191 (268 depois da reconversão) | 125 (48 depois da reconversão) |
| Precedente normativo | 11 | 72 | 2 | — | 46 |

Os números acima são da coleta, com a tabela 1.4. Depois da reconversão pela tabela 1.5, 77 OJs passaram de `cancelado` para `superado`; súmulas e PNs não mudaram.

O literal é o parêntese de situação inteiro do cabeçalho; por isso há muitos literais distintos.

Literais de situação fora da tabela de prefixos: 0. Rótulos de órgão fora da tabela: 0.

### Textos comparados com a fonte

Os **1.225 TXT** (463 súmulas, 642 OJs e 120 PNs) foram comparados com uma conversão independente do mesmo RTF, feita pelo `textutil` do macOS e delimitada pela mesma regra de parágrafos. Todos são **idênticos**.

Exemplos (cabeçalho → texto gravado):

- **Súmula 1**
  - Cabeçalho: `SUM-1⇥PRAZO JUDICIAL (mantida) – Res. 121/2003, DJ 19, 20 e 21.11.2003.` → situação `(mantida)`, convertida em `vigente`.
  - Texto: "Quando a intimação tiver lugar na sexta-feira, ou a publicação com efeito de intimação for feita nesse dia, o prazo judicial será contado da segunda-feira imediata, inclusive, salvo se não houver expediente, caso em que fluirá no dia útil que se seguir."
- **Súmula 463**
  - Cabeçalho: `SUM-463⇥aSSISTÊNCIA JUDICIÁRIA GRATUITA. COMPROVAÇÃO (conversão da Orientação Jurisprudencial nº 304 da SBDI-1, …)`, com o "aSSISTÊNCIA" como publicado → `vigente`.
  - Texto: dois itens separados por quebra de linha, começando por "I – A partir de 26.06.2017, para a concessão da assistência judiciária gratuita à pessoa natural…".
- **OJ 1 do Pleno/OE**
  - Cabeçalho sem parêntese de situação → `Sem marca de situação no Livro do TST`, convertida em `vigente`.
  - Texto: "Há dispensa da expedição de precatório, na forma do art. 100, § 3º, da CF/1988, … na determinação de seqüestro da quantia devida pelo ente público."
- **OJ 421 da SBDI-1**
  - Situação: `(atualizada em decorrência do CPC de 2015)` → `vigente`.
  - Texto: "A condenação em honorários advocatícios nos autos de ação de indenização por danos morais e materiais decorrentes de acidente de trabalho…".
- **PN 1**
  - Cabeçalho: `PN-1⇥⇥ANTECIPAÇÃO SALARIAL TRIMESTRAL (negativo) – (cancelado pela SDC em sessão de 14.09.1998 - …)`.
  - `positivo_negativo` = `negativo`; situação convertida em `cancelado`.
  - Texto: "Não se concede antecipação salarial trimestral."
- **PN 120**
  - Situação: `(positivo) - (Res. 176/2011, …)`, sem parêntese de situação, portanto `vigente`.
  - Texto: "A sentença normativa vigora, desde seu termo inicial até que sentença normativa, convenção coletiva de trabalho ou acordo coletivo de trabalho superveniente produza sua revogação, expressa ou tácita, respeitado, porém, o prazo máximo legal de quatro anos de vigência."

### Repetitivos: `SEM_COLETA_AUTOMATICA` em 30/11/2026

**A inspeção leu tudo** (`--inspecionar`, 19:56:21 a 19:56:34):

| Espécie | Temas | Lacunas | Classificação | Erros |
|---|---|---|---|---|
| IRR | 320 (1 a 320) | 0 | 223 em "Precedentes Vinculantes" (`TESE`) e 97 `QUESTAO` | 0 |
| IAC | 3 | 0 | 1 sem texto (inadmitido), 1 `TESE`, 1 `QUESTAO` | 0 |
| IRDR | 2 | 0 | 1 `TESE` (suspensa) e 1 `QUESTAO` | 0 |

Os temas 168 e 272 têm texto diferente entre a Tabela Completa e "Precedentes Vinculantes", só por espaço e ponto final. O código registra essa diferença em `campos_fonte_json`.

**A primeira coleta não terminou:**
- às 19:56:39 a Tabela Completa respondeu 200;
- às 19:56:44, a página de IAC respondeu **HTTP 202 Accepted com corpo vazio**, e o `robots.txt` também;
- a coleta parou com `FonteInvalida` ("tabela não encontrada");
- na segunda tentativa da mesma rodada, o `robots.txt` e a Tabela Completa já vieram com 202 vazio.

Até ali, o robô tinha feito 37 pedidos ao `www.tst.jus.br` em cerca de 2 minutos, com intervalo de 2 a 5 s entre eles.

**Leitura:** é a forma típica do desafio do AWS WAF. O log guarda só o código HTTP, e por isso não há confirmação pelos cabeçalhos. Pela regra 4.8.2, não houve nova tentativa.

**Nada foi gravado no banco.** Ficaram dois arquivos de captura vazios (0 bytes) em `dados/capturas/tst-repetitivos/`, sem linha na tabela `captura`, e o primeiro arquivo da Tabela Completa (731 KB).

**Correção no cliente:**
- HTTP 202 sem corpo e o cabeçalho `x-amzn-waf-action` passaram a ser `AcessoBloqueado`;
- `robots.txt` com desafio bloqueia o domínio inteiro.

Antes da correção, um `robots.txt` com 202 vazio seria lido como "tudo permitido".

## Níveis

| Tribunal | Espécie | Nível | Observação |
|---|---|---|---|
| TST | `SUMULA` | `CERTIFICADO_COM_RESSALVAS` | Livro de 26/09/2025; falta conferir com Pangea/BNP. |
| TST | `OJ` (5 órgãos) | `CERTIFICADO_COM_RESSALVAS` | Idem. |
| TST | `PRECEDENTE_NORMATIVO` | `CERTIFICADO_COM_RESSALVAS` | Idem. |
| TST | `TEMA_REPETITIVO`, `IAC`, `IRDR` | `SEM_COLETA_AUTOMATICA` (30/11/2026) | HTTP 202 sem corpo (provável AWS WAF) depois de 37 pedidos em 2 min. |

## Pendências

1. **Repetitivos do TST:** fica para o dono decidir se e quando fazer uma única nova tentativa, num outro dia e com poucos pedidos (são 5 por coleta). Se vier de novo 202 vazio, agora o cliente classifica como bloqueio.
2. **Livro de 26/09/2025:** o que o TST mudou depois disso não entra. A fonte atual (`jurisprudencia.tst.jus.br`) é proibida pelo robots. Falta conferir com Pangea/BNP.
3. Conversões do TST: resolvidas pelo dono e aplicadas (77 OJs reconvertidas).
4. **Ritmo:** agora `www.tst.jus.br` tem 10 a 15 s entre pedidos. Continua valendo ler menos vezes o mesmo documento: os três comandos do Livro baixam o mesmo RTF de 23 MB.
7. **1.875 eventos de reconversão no STJ**, gravados sem pedido do dono (acima). Fica para o dono decidir se ficam como estão.
5. A ligação entre súmula e OJ de origem (`ex-OJ…` em `ex_referencias`) e entre IRR e súmula está fora do escopo e fica para um brief próprio.
6. A extensão `.bin` das capturas RTF pode ser corrigida em `captura.py` num brief futuro.
