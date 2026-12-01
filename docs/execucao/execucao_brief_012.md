# Execução do brief 012 — STM: súmulas e precedentes qualificados

Data: 2026-11-30 (fase 1) e 2026-12-01 (fases 2 a 5). Resultado: **súmulas do STM
coletadas pela página oficial**: 18 súmulas, 12 em vigor e 6 canceladas, sem saltos. A
segunda coleta não gravou nada. Temas repetitivos, IRDR e IAC do STM: **não encontrados em
fonte permitida**. Gate verde (255 testes).

## Fontes conferidas (fase 1, 2026-11-30)

Todos os pedidos saíram pelo `ClienteHttp`, com a identificação completa do projeto.

| Endereço | Resultado |
|---|---|
| `www.stm.jus.br/robots.txt` | 200; permite `/processos/` |
| `www2.stm.jus.br/robots.txt` | 200; permite o domínio, exceto `/pesquisa/` e outros caminhos (não usado) |
| `dspace.stm.jus.br/robots.txt` | 200; `Crawl-delay: 10` e proibição de `/discover` (não usado) |
| `www.stm.jus.br/` | 200; o menu "Processos" leva a "Súmulas" e a `jurisprudencia.stm.jus.br` |
| `www.stm.jus.br/processos/sumulas` | 200; **página oficial com as súmulas 1 a 18** |
| `jurisprudencia.stm.jus.br/robots.txt` | 200 com `User-agent: *` / `Disallow: /`. O domínio inteiro é proibido. |

- **Total de pedidos:** 9. O `robots.txt` de `jurisprudencia.stm.jus.br` foi lido 4 vezes: duas pelo explorador, uma com registro do código HTTP e uma para ler o conteúdo e registrar o motivo da proibição.
- **Domínio proibido:** nenhuma página de `jurisprudencia.stm.jus.br` foi pedida.

**Escolha da fonte (regra 4.8.4):**
- Não há dado estruturado oficial. A página oficial existe e não tem bloqueio.
- Por isso o PDF do Regimento Interno não foi lido.
- O total da página (18) é maior que o citado no brief para 2019 (16), porque inclui a súmula 17 (2019) e a súmula 18 (2022). Não há divergência a resolver.

**Repetitivos, IRDR e IAC:**
- O menu do portal não tem página de temas repetitivos, IRDR, IAC nem precedentes qualificados.
- A pesquisa de jurisprudência está em domínio proibido pelo `robots.txt`.
- Decisão do dono: STM/TEMA_REPETITIVO fica registrado como "não encontrado em fonte permitida".
- `stm_repetitivos.py` não foi criado.

## Decisões do dono

1. **Verbete:** o parágrafo como publicado, aspas incluídas. Saem só o rótulo "Texto anterior:" e o parêntese de publicação do fim.
2. **Nível:** STM/SUMULA = `CERTIFICADO_COM_RESSALVAS`, com conferência pendente no Pangea/BNP. O motivo é o selo "Expirado" do artigo.
3. **STM/TEMA_REPETITIVO:** não encontrado em fonte permitida.

## Fase 2 — crítica

A proposta foi conferida contra o `AGENTS`, o plano e o brief. Dois ajustes de assinatura foram feitos, ambos sem mudar o comportamento proposto:

- **Retorno de `ler_pagina`.** Devolve `LeituraPagina` (súmulas, blocos rejeitados, selos do artigo), e não `list[SumulaStm]`. Isso é preciso para gravar `QUEBRA_COLETA` e `DUPLICIDADE` por súmula, como no TST, e para levar o selo "Expirado" aos campos.
- **Funções públicas a mais.** `recortar_verbete` e `referencias` ficaram públicas para teste direto.

## Recorte (implementado)

Dentro de `div[itemprop=articleBody]`, filhos diretos `p` e `div`. Cada súmula tem as partes abaixo.

| Parte | Onde | Destino |
|---|---|---|
| cabeçalho | `<p>` `SÚMULA Nº n - [marca] (publicação)`, aceitando `Nº`, `N°` e espaço após "(" | número; marca = situação literal; parêntese → `publicacao` |
| verbete | o `<p>` seguinte, `html_v1` + corte das pontas | texto do enunciado, aspas incluídas |
| "Texto anterior:" no início (súmulas 1, 2, 4 e 6) | rótulo do verbete | sai do texto; `texto_anterior: true` |
| parêntese final iniciado por `(DJ`, `(BJM` ou `(Aprovada`, com o ponto seguinte (súmulas 1, 2, 3, 4, 6 e 15) | fim do verbete | sai do texto; `publicacao_verbete` |
| acordeão "Referências" (ausente nas súmulas 7, 8, 16, 17 e 18) | `<div>` seguinte | `referencias`: `{texto, url, sessao}`, inclusive linhas sem link |
| selo do artigo ("Expirado") | `span.label` do cabeçalho do artigo | `selos_do_artigo` |

**Situação:**
- A marca "Cancelada" é convertida para `cancelado`.
- Sem marca, a situação fica "Sem marca de situação na página do STM", convertida para `vigente`.
- Marca fora da tabela, partes fora do padrão (por exemplo, dois parágrafos de verbete) ou cabeçalho fora do padrão viram `QUEBRA_COLETA`, sem repetir o evento.
- Número repetido vira `DUPLICIDADE`.
- Página sem `articleBody` ou com conteúdo antes da primeira súmula: a coleta para (`FonteInvalida`) sem gravar enunciados.

## Arquivos

**Criados:**
- `src/claw_precedentes/fontes/stm_sumulas.py`
- `tests/fixtures/stm/sumulas.html` (sintético)
- `tests/fontes/test_stm_sumulas.py`, com 9 testes:
  - recorte;
  - contagens, salto e segunda coleta sem gravação;
  - campos gravados;
  - situação fora da tabela;
  - partes fora do padrão e número repetido;
  - página sem corpo;
  - desafio;
  - inspeção sem gravação;
  - conversão de espécie.
- `docs/execucao/execucao_brief_012.md`

**Alterados:**
- `src/claw_precedentes/cli.py`: `coletar stm-sumulas [--inspecionar]`.
- `src/claw_precedentes/vocabularios/conversao_especie.json`: versão 1.2, com `SUMULA` / `STM` → `sumula`, sem nível, motivo "nível inexistente na escala do pandora_96".
- `src/claw_precedentes/vocabularios/conversao_situacao.json`: versão 1.6, com a família `STM`.

## Coleta real (2026-12-01)

Foram 4 pedidos: `robots.txt` e página, duas vezes (00:37:30 a 00:37:37).

| | Primeira | Segunda |
|---|---|---|
| súmulas lidas | 18 | 18 |
| enunciados novos | 18 | 0 |
| versões novas | 18 | 0 |
| mudanças de situação | 0 | 0 |
| saltos | 0 | 0 |
| itens com erro | 0 | 0 |

**Literais de situação:**

| Literal | Convertido | Súmulas |
|---|---|---|
| `Cancelada` | `cancelado` | 6 (1, 2, 4, 6, 10 e 15) |
| `Sem marca de situação na página do STM` | `vigente` | 12 |

**Conferência dos textos:**
- Nas 18 súmulas, "Texto anterior: " + texto guardado + " " + `publicacao_verbete` reproduz o parágrafo de uma extração independente da mesma página. Essa extração usa expressão regular e `html.unescape`. Na comparação, U+00A0 e espaço contam como iguais, só por causa da junção.
- Três verbetes guardados:
  - **Súmula 1 (cancelada, com "Texto anterior"):** "Desclassifica-se para o art. 187, do CPM, a deserção especial prevista no art. 190, do mesmo diploma legal, … não se configurando afronta ao art. 437, alínea "a”, do Código de Processo Penal Militar." Parêntese retirado: "(DJ1, 02-05-1980, p. 3021)."
  - **Súmula 3 (em vigor):** "\"Não constituem excludentes de culpabilidade, nos crimes de deserção e insubmissão, alegações de ordem particular ou familiar desacompanhadas de provas.\"" Parêntese retirado: "(Aprovada – DJ1, 02.05.1980, p. 3021)."
  - **Súmula 15 (cancelada, sem "Texto anterior"):** "\"A alteração do art. 400 do CPP, trazida pela Lei nº 11.719, … não se aplica à Justiça Militar da União.\"" Parêntese retirado: "(BJM N° 01, de 04.01.13, DJe N° 070, de 18.04.13; republicada no DJe N° 149, de 02.09.14)."
- O texto mantém o que a página publica: as aspas mistas da súmula 1 (`"a”`), o espaço antes do ponto final da súmula 2 ("Militar .") e os U+00A0 do meio do texto.

**Banco depois da coleta:** enunciado 6.440, versão 6.373, evento 8.578, salto 163.

## Classificação

| Tribunal | Tipo | Nível | Motivo | Verificado em |
|---|---|---|---|---|
| STM | `SUMULA` | `CERTIFICADO_COM_RESSALVAS` | página oficial com selo "Expirado" e sem data de alteração; conferência pendente no Pangea/BNP | 2026-12-01 |
| STM | `TEMA_REPETITIVO` | — | não encontrado em fonte permitida (`jurisprudencia.stm.jus.br` proíbe tudo no `robots.txt`) | 2026-11-30 |

## Gate

```
255 passed in 4.86s
GATE VERDE
```

## Pendências

1. Conferir as 18 súmulas do STM com o Pangea/BNP.
2. Se o dono indicar uma fonte oficial permitida para repetitivos, IRDR ou IAC do STM, ela entra em outro brief.
