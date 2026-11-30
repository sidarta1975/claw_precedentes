# Execução do brief 009 — STF: súmulas vinculantes, súmulas e temas de repercussão geral

**Data:** 2026-11-30 · **Executor:** Claude Code

Resultado: os três tipos do STF foram implementados e coletados. Cada um tem seu próprio módulo e seu próprio comando. A segunda coleta real de cada tipo não gravou nada: 0 enunciados, 0 versões, 0 eventos e 0 saltos novos. Gate verde.

## Fase 1 — as fontes

### Acesso

- O `robots.txt` de `portal.stf.jus.br` proíbe só `/processos`. Nenhum endereço usado respondeu com desafio anti-robô.
- A Corte Aberta (`transparencia.stf.jus.br`) tem só painéis Qlik, sem arquivo para baixar. Por isso não serve como dado estruturado.

### Escolha da fonte, pela ordem de preferência (AGENTS, regra 4.8.4)

| Tipo | Fonte usada | Por quê |
|---|---|---|
| Súmula vinculante | Página oficial: `jurisprudencia/sumariosumulas.asp?base=26` (lista) e uma página por súmula | Não há dado estruturado oficial para baixar. A página vem antes do PDF. |
| Súmula | Página oficial: `sumariosumulas.asp?base=30` (lista) e uma página por súmula | O mesmo motivo. |
| Tema de repercussão geral | JSON oficial: `POST repercussaogeral/retornartesesrepercussaogeral.asp`, com `tipo=com` e `tipo=sem` (o mesmo que a página `teses.asp` carrega) | É dado estruturado, o primeiro na ordem de preferência. |

### O que foi conferido na fase 1

- **Súmulas vinculantes:** 63 itens (1 a 63, sem lacuna). Só a 9 tem marca, `(cance​lada)`, com um espaço de largura zero dentro da palavra.
- **Súmulas:** 736 itens (1 a 736, sem lacuna). Marcas: cancelada 6, revogada 4, superada 1, alterada 1.
- **Repercussão geral:** 819 temas em `com` e 473 em `sem`, sem sobreposição. São 1.292 temas, com maior número 1455 e 163 números ausentes.

## Decisões do dono (fase 1)

1. Do enunciado só se cortam espaços e quebras das pontas. A regra fica registrada no método: `html_v1+pontas`, campo `corte_pontas`.
2. A marca de situação no fim do enunciado (por exemplo `<em>(cancelada)</em>`) sai do texto. Ela só é tirada quando é idêntica à marca do item na lista e está no fim do parágrafo. O literal fica em `campos_fonte_json.marca_no_texto`. Qualquer outro conteúdo fica no texto. Há teste com súmula cancelada.
3. "Sem repercussão geral (lista de teses)" é convertido para `vigente`.
4. Aprovados:
   - `ClienteHttp.postar`;
   - o módulo comum `stf_paginas_sumulas.py`;
   - `extracao_html.py`;
   - temas sem tese registrados como salto (o tratamento deles fica para um brief próprio);
   - a duração das coletas.

## Regras de texto

- **Páginas de súmula (`html_v1+pontas`):** o texto é o primeiro `div.parCOM` depois do título "Súmula [Vinculante] N", pela regra `html_v1`:
  - etiquetas removidas e entidades decodificadas;
  - `<br>` vira quebra de linha;
  - `script` e `style` ignorados.

  Depois, só as pontas são cortadas: espaço, espaço inseparável (U+00A0), tabulação, CR e LF. O miolo fica como está, com quebras `\r\n` e espaços inseparáveis internos. Os demais pares título/`parCOM` da página ("Precedente Representativo", "Observação", "Legislação" etc.) vão para `campos_fonte_json.secoes`.
- **Espaço inseparável nas pontas (acréscimo na implementação):** a lista original de pontas era espaço, tabulação, CR e LF. Uma fixture terminada em `&nbsp;` mostrou que o U+00A0 também precisava entrar, porque é espaço de ponta como os outros. O valor está no campo `corte_pontas` de cada versão.
- **Repercussão geral (`json_campo`):** o texto é `descricaoTese` exatamente como está, sem nenhum corte. Os outros campos do item vão para `campos_fonte_json`, junto com `lista` (`com` ou `sem`) e "Última Atualização", lida da página `teses.asp`.

## O que foi feito

| Arquivo | Mudança |
|---|---|
| `src/claw_precedentes/fontes/stf_sumulas_vinculantes.py` | Novo. Configuração da base 26 e `coletar` e `inspecionar`. |
| `src/claw_precedentes/fontes/stf_sumulas.py` | Novo. Configuração da base 30. |
| `src/claw_precedentes/fontes/stf_paginas_sumulas.py` | Novo. Módulo comum (aprovado): lê a lista e as páginas, remove a marca do fim, registra versões, saltos e duplicidades. Se alguma página não confere ou a contagem difere, para antes de gravar enunciados. |
| `src/claw_precedentes/fontes/stf_repercussao_geral.py` | Novo. Lê as listas `com` e `sem` por POST. Tema repetido vira `DUPLICIDADE`; tese vazia ou número não numérico vira `QUEBRA_COLETA`; os ausentes viram salto. |
| `src/claw_precedentes/extracao_html.py` | Novo (aprovado). `texto_html_v1`, `aparar_pontas` e `secoes` (pares `div.titulo` + `div.parCOM`). |
| `src/claw_precedentes/registro.py` | Recebe `registrar_saltos`, generalizado por tribunal, espécie e explicação, e `registrar_sem_texto`, que grava o enunciado e o evento `COLETA` com `sem_texto: true`, sem versão. |
| `src/claw_precedentes/fontes/stj_sumulas_pdf.py` | `registrar_saltos` passa a delegar a `registro.registrar_saltos`, com o mesmo comportamento. |
| `src/claw_precedentes/coleta/http.py` | `postar(url, dados)` (aprovado). Os cookies são apagados antes de cada pedido (veja a nota abaixo). |
| `src/claw_precedentes/cli.py` | `coletar stf-sumulas-vinculantes`, `coletar stf-sumulas` e `coletar stf-repercussao-geral`, cada um com `--inspecionar`. |
| `src/claw_precedentes/vocabularios/conversao_situacao.json` | Versão 1.3, com a família `STF` (tabela abaixo). |
| `AGENTS_claw_precedentes.md` | Seção 4, regra 8, sub-itens 1 a 4: regra de acesso. |
| `tests/fixtures/stf/` | Fixtures sintéticas com a estrutura real e textos inventados. |
| `tests/fontes/test_stf_sumulas.py`, `tests/fontes/test_stf_repercussao_geral.py`, `tests/test_extracao_html.py`, `tests/coleta/test_http.py` | Testes. |

### Arquivos fora do Escopo do brief

- `extracao_html.py`, `stf_paginas_sumulas.py` e a mudança em `http.py` (`postar`) foram aprovados pelo dono na fase 1.
- **Cookies apagados a cada pedido (`http.py`):** isso concretiza o sub-item 4.8.2 que o próprio brief põe no AGENTS ("o cliente não reenvia cookies"). O `httpx.Client` guardava os cookies entre pedidos. Agora `cliente.cookies.clear()` roda antes de cada GET ou POST. Há teste em `tests/coleta/test_http.py`.
- `stj_sumulas_pdf.py` muda só porque `registrar_saltos` foi para `registro.py`, o que o brief manda.
- `tests/test_extracao_html.py` e `tests/coleta/test_http.py` são testes dos arquivos acima.

### Família `STF` em `conversao_situacao.json`

| Literal | Convertido |
|---|---|
| `Em vigor (lista oficial do STF)` (item sem marca na lista) | `vigente` |
| `(cancelada)` | `cancelado` |
| `(cance​lada)` (com espaço de largura zero, como publicado na súmula vinculante 9) | `cancelado` |
| `(revogada)` | `cancelado` |
| `(superada)` | `superado` |
| `(alterada)` | `alterado` |
| `Com repercussão geral (lista de teses)` | `vigente` |
| `Sem repercussão geral (lista de teses)` | `vigente` |

## Testes

Todos sem rede, com fixtures sintéticas:

- **Súmulas vinculantes:**
  - primeira coleta: 3 enunciados, 3 versões, 3 eventos e 1 salto;
  - a segunda coleta não grava nada;
  - o texto preserva quebra e espaço inseparável internos;
  - o literal `(cance​lada)` é preservado e convertido para `cancelado`;
  - as seções vão para `campos_fonte_json`.
- **Súmulas:**
  - a marca no fim sai do texto e fica em `marca_no_texto`;
  - "(revogada)" no meio do texto fica no texto;
  - página que é só marca vira `sem_texto` e não se repete na segunda coleta;
  - mudança de texto gera `NOVA_VERSAO_TEXTO`, e mudança de marca gera `MUDANCA_SITUACAO`;
  - página que não confere para antes de gravar e registra a fase `ERRO`;
  - item repetido na lista gera uma única `DUPLICIDADE`;
  - lista fora do padrão para a coleta;
  - desafio anti-robô gera `AcessoBloqueado` e a fonte é pulada;
  - `--inspecionar` não grava.
- **Repercussão geral:**
  - contagens e saltos;
  - o texto é igual a `descricaoTese`, inclusive o espaço final;
  - situação e "Última Atualização" registradas;
  - duplicidade e tese vazia;
  - JSON inválido para a coleta;
  - a segunda coleta não grava nada.
- **STJ:** os testes das fontes do STJ continuam passando com `registrar_saltos` em `registro.py`.

Gate:

```
203 passed
GATE VERDE
```

## Coleta real (2026-11-30)

### Contagens

| Tipo | Execução | Total na fonte | Lidos | Maior número | Enunciados / versões novos | Saltos novos | Sem texto | Erros |
|---|---|---|---|---|---|---|---|---|
| Súmula vinculante, 1ª | 20261130-193927-188c7e87 | 63 | 63 | 63 | 63 / 63 | 0 | 0 | 0 |
| Súmula vinculante, 2ª | 20261130-194320-e5ff64c3 | 63 | 63 | 63 | 0 / 0 | 0 | 0 | 0 |
| Súmula, 1ª | 20261130-194731-4ff17b3a | 736 | 736 | 736 | 736 / 736 | 0 | 0 | 0 |
| Súmula, 2ª | 20261130-203128-47324bde | 736 | 736 | 736 | 0 / 0 | 0 | 0 | 0 |
| Repercussão geral, 1ª | 20261130-193837-b3d799e2 | 819 com + 473 sem = 1.292 | 1.292 | 1455 | 1.292 / 1.292 | 163 | — | 0 |
| Repercussão geral, 2ª | 20261130-193848-3e48961e | 1.292 | 1.292 | 1455 | 0 / 0 | 0 | — | 0 |

Banco antes e depois (enunciado / versão / evento / salto):

| Momento | enunciado | versão | evento | salto |
|---|---|---|---|---|
| Antes do brief | 3039 | 3039 | 3225 | 0 |
| Depois da repercussão geral | 4331 | 4331 | 4517 | 163 |
| Depois das súmulas vinculantes | 4394 | 4394 | 4580 | 163 |
| Depois das súmulas | 5130 | 5130 | 5316 | 163 |

Depois de cada segunda coleta, as quatro contagens ficaram iguais às da primeira. Os eventos do STF somam 2.091 (1.292 + 63 + 736), um `COLETA` por enunciado e nenhum evento de erro.

As capturas repetidas não duplicam arquivo. A segunda coleta gravou linhas novas em `captura`, mas os bytes eram iguais:

| Fonte | Linhas em `captura` | Arquivos distintos |
|---|---|---|
| `stf-sumulas-vinculantes` | 128 | 64 |
| `stf-sumulas` | 1.474 | 737 |
| `stf-repercussao-geral` | 6 | 3 |

"Última Atualização" da página `teses.asp` foi 30/11/2026 16:20:30 nas duas coletas. Mais cedo no mesmo dia, durante a inspeção, era 16:05:17.

### Literais de situação

| Tipo | Literal | Quantidade | Convertido |
|---|---|---|---|
| Súmula vinculante | `Em vigor (lista oficial do STF)` | 62 | vigente |
| Súmula vinculante | `(cance​lada)` | 1 (SV 9) | cancelado |
| Súmula | `Em vigor (lista oficial do STF)` | 724 | vigente |
| Súmula | `(cancelada)` | 6 | cancelado |
| Súmula | `(revogada)` | 4 | cancelado |
| Súmula | `(superada)` | 1 | superado |
| Súmula | `(alterada)` | 1 | alterado |
| Repercussão geral | `Com repercussão geral (lista de teses)` | 819 | vigente |
| Repercussão geral | `Sem repercussão geral (lista de teses)` | 473 | vigente |

### Marca no texto

- **Súmulas:** a marca estava no fim do enunciado em todas as 12 súmulas marcadas: 3, 4, 152, 274, 301, 359, 388, 394, 563, 584, 599 e 619. Saiu do texto, e o literal ficou em `marca_no_texto`. Em todas, o literal no texto é idêntico ao da lista.
- **Súmula vinculante 9:** está cancelada na lista, mas o enunciado não traz marca. O texto ficou inteiro e `marca_no_texto` é nulo.
- Nenhuma página ficou sem texto.

### Saltos

- Súmulas vinculantes e súmulas: nenhum.
- Repercussão geral: 163 temas não aparecem nem em `com` nem em `sem`. São os temas sem tese publicada. Vão de 38 a 1454, com explicação "não aparece em teses de repercussão geral (com e sem) em 2026-11-30".

### Textos comparados com a fonte

A conferência foi feita contra o arquivo capturado. O HTML ou JSON original foi lido em bytes e o texto foi refeito por um caminho independente do código do projeto, com expressão regular e `html.unescape`. Resultados:

- páginas de súmula: os TXT de todas as 799 conferem (63 súmulas vinculantes + 736 súmulas);
- repercussão geral: todos os 1.292 TXT são idênticos a `descricaoTese`.

Exemplos:

**Súmula vinculante 1** (`sumula=1185`). HTML: `<div>\r\n\tOfende a garantia constitucional do ato jurídico perfeito a decisão que, sem ponderar as circunstâncias do caso concreto, desconsidera a validez e a eficácia de acordo constante de termo de adesão instituído pela Lei Complementar 110/2001.` → TXT: `Ofende a garantia constitucional do ato jurídico perfeito a decisão que, sem ponderar as circunstâncias do caso concreto, desconsidera a validez e a eficácia de acordo constante de termo de adesão instituído pela Lei Complementar 110/2001.`

**Súmula vinculante 9** (cancelada, `sumula=1212`). HTML: `<p>\r\n\tO disposto no artigo 127 da Lei 7.210/1984&nbsp;(Lei de Execução Penal)&nbsp;foi recebido pela ordem constitucional vigente,&nbsp;e não se lhe aplica o limite temporal previsto no <em>caput</em> do artigo&nbsp;58.</p>` → TXT, com os U+00A0 internos preservados: `O disposto no artigo 127 da Lei 7.210/1984\xa0(Lei de Execução Penal)\xa0foi recebido pela ordem constitucional vigente,\xa0e não se lhe aplica o limite temporal previsto no caput do artigo\xa058.`

**Súmula vinculante 63** (`sumula=9519`). TXT: `O tráfico privilegiado (art. 33, § 4º, da Lei 11.343/2006) não configura crime hediondo, afastando-se a aplicação dos parâmetros mais rigorosos de progressão de regime e de livramento condicional.` É igual ao `<p>` da página, sem as pontas.

**Súmula 3** (superada, `sumula=1306`). HTML: `<p>\r\n\tA imunidade concedida a deputados estaduais é restrita à Justiça do Estado. <em>(superada)</em></p>` → TXT: `A imunidade concedida a deputados estaduais é restrita à Justiça do Estado.`, com `marca_no_texto` = `(superada)`.

**Súmula 63** (`sumula=3611`). É o único enunciado das súmulas com quebra de linha no miolo. O TXT guarda o miolo `...há mais de\n\r\n\tseis meses...` exatamente como sai pela regra `html_v1`.

**Súmula 736** (`sumula=2243`). TXT: `Compete à justiça do trabalho julgar as ações que tenham como causa de pedir o descumprimento de normas trabalhistas relativas à segurança, higiene e saúde dos trabalhadores.`

**Repercussão geral:**

- tema 1 (`com`): igual a `descricaoTese`;
- tema 255 (`sem`): igual a `descricaoTese`;
- tema 282 (`com`): igual a `descricaoTese`, com o espaço final preservado.

## Pendências

1. **163 temas de repercussão geral sem tese** (38 a 1454) estão só como salto. Saber se cada um existe, qual a sua situação e qual a questão submetida pede uma fonte própria, como a página do tema. É um brief próprio, planejado, não existe.
2. **"Última Atualização" muda durante o dia** (16:05:17 e depois 16:20:30 em 30/11/2026). Ela fica em `campos_fonte_json`, mas não entra na impressão do texto. Se o JSON mudar só nesse campo, a captura é nova, mas a versão não. Se a tese mudar, vira `NOVA_VERSAO_TEXTO`.
3. **Duração:** com intervalo de 2 a 5 s, a coleta das súmulas leva cerca de 43 min (737 pedidos) e a das súmulas vinculantes cerca de 4 min. A repercussão geral leva poucos segundos (3 pedidos).
4. **Súmula vinculante 9:** cancelada na lista, sem marca no texto. O literal da lista tem um espaço de largura zero (`​`), registrado como veio e convertido pela tabela. Se o STF corrigir o literal, a mudança vai gerar `MUDANCA_SITUACAO` entre dois literais que convertem para o mesmo valor.
5. `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md` vão no fechamento com o texto que o Claude App escreveu: o brief 009 aparece como "escrito, a executar". Atualizar para "executado" cabe ao Claude App.
