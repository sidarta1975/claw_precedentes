# Brief 008 — Súmulas do STJ pelo PDF oficial de enunciados

**Projeto:** `claw_precedentes` · **Data:** 2026-11-30 · **Depende de:** briefs 006 e 007 (este encerrado na fase 1)

## Objetivo

Coletar as súmulas do STJ pelo PDF oficial de enunciados, que o próprio STJ publica e que responde sem bloqueio, e gravá-las pelo mesmo caminho das outras fontes: original guardado, texto do enunciado, versões, situação e eventos. Uma segunda execução não grava nada.

## Por que

- A página de súmulas do STJ (`scon.stj.jus.br/SCON/sumstj/`) barra robôs com desafio do Cloudflare. Por isso o brief 007 a classificou como `SEM_COLETA_AUTOMATICA`.
- O PDF de enunciados está no mesmo site e respondeu 200, `application/pdf`, sem desafio (conferido em 30/11/2026).
- Baixar um documento público que o servidor entrega livremente, uma vez por coleta, identificado e no ritmo do Crawl-Delay, não é contornar bloqueio. Se o PDF passar a ter desafio, a fonte para como `AcessoBloqueado`, sem outra tentativa.
- **Decisão do dono (2026-11-30):** fica revogada, para esta fonte, a vedação do brief 007 ao uso do PDF.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/briefs/brief_claw_precedentes_007_sumulas_do_stj_2026-11-30.md`. Valem os itens 6 (identificador), 7 (saltos), 8 (eventos de erro), 9 (inspecionar) e 10 (fim da coleta), com a fonte trocada para o PDF.
3. `docs/execucao/execucao_brief_007.md`
4. `src/claw_precedentes/fontes/stj_precedentes_qualificados.py`, como modelo

## A fonte

- **PDF:** `https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf`
- Pelo que a busca mostrou, cada súmula aparece com o número, o enunciado, o órgão julgador e as datas, por exemplo `(TERCEIRA SEÇÃO, julgado em 20/6/2024, DJe de 24/6/2024)`. A estrutura exata é conferida na fase 1.
- **Não se sabe ainda:** se o PDF traz as canceladas. A página de súmulas tem outro PDF só de canceladas, cujo endereço não se conhece, porque a página que o lista está bloqueada.

## Escopo

Criar:

- `src/claw_precedentes/fontes/stj_sumulas_pdf.py`
- `src/claw_precedentes/extracao_pdf.py`: extração de texto de PDF, reaproveitável pelas próximas fontes em PDF
- `tests/fixtures/stj_sumulas_pdf/`: PDF **sintético** com a mesma diagramação, gerado por script de teste e com textos inventados
- `tests/fontes/test_stj_sumulas_pdf.py`
- `tests/test_extracao_pdf.py`
- `docs/execucao/execucao_brief_008.md`

Alterar:

- `pyproject.toml`: dependência `pypdf`, só biblioteca Python e sem programa externo;
- `src/claw_precedentes/cli.py`: `coletar stj-sumulas-pdf`, com `--inspecionar`;
- `src/claw_precedentes/registro.py`: recebe a função de gravar evento sem repetir, hoje em `fontes/stj_precedentes_qualificados.py`, sem mudar o comportamento da fonte de temas;
- `src/claw_precedentes/vocabularios/conversao_situacao.json`: literais de situação das súmulas.

## Fora do escopo

- A página de súmulas bloqueada, as súmulas anotadas e os precedentes de origem.
- Ligação entre súmula e tema.
- OCR. Se o PDF não tiver camada de texto, parar e perguntar.

## Especificação

1. **Download.** Uma leitura do PDF por coleta, pelo `ClienteHttp`. O PDF passa pela captura: os bytes originais ficam guardados e o mesmo arquivo não é gravado de novo.
2. **Texto do enunciado.** É o texto da camada de texto do PDF, como o `pypdf` o extrai, só com estas regras fixas:
   - **Páginas:** as páginas são lidas em ordem e o texto delas é juntado com quebra de linha.
   - **Recorte:** o enunciado começa logo depois do rótulo da súmula (por exemplo `SÚMULA 669`). Ele termina antes do parêntese de órgão e datas, ou antes do rótulo da súmula seguinte. Os limites exatos são fixados na fase 1.
   - **Remoção de elementos de página:** cabeçalho, rodapé, número de página e links do tipo `https://scon.stj.jus.br/...` só são removidos quando a fase 1 mostrar que se repetem em todas as páginas. A lista do que se remove fica no código e no relatório.
   - **Sem outros ajustes:** as quebras de linha do PDF ficam como estão, sem juntar palavras hifenizadas e sem corrigir nada.
   - **Método registrado:** `metodo_texto = "pdf_pypdf_v1"` e a versão do `pypdf` em `campos_fonte_json`.
3. **Campos do item.** Órgão julgador, data de julgamento e data do DJe, com os rótulos e os valores literais, ficam em `campos_fonte_json`, junto com a página do PDF onde a súmula está.
4. **Situação.**
   - Se o PDF marcar a súmula como cancelada, o literal é o que o PDF escreve.
   - Se não marcar, o literal é `Em vigor (PDF de enunciados)`.
   - Súmula que não está no PDF fica como salto (item 7 do brief 007). Ela não é marcada como cancelada por dedução.
   - Os literais novos entram em `conversao_situacao.json`.
5. **Conferência de completude.** O total de súmulas lidas e o maior número lido entram no relatório. Na fase 1, conferir se o PDF traz da 1 até a última súmula (676 em 30/11/2026) ou só as vigentes.
6. **Mudança no PDF.** Se o texto de uma súmula mudar entre coletas, entra nova versão e evento `NOVA_VERSAO_TEXTO`, como nas outras fontes. Se a mudança for só de diagramação, aparece como versão nova. Isso é esperado, e o relatório mostra a diferença.

## Quando parar e perguntar ao dono

- O PDF passa a ter desafio anti-robô ou vira imagem sem texto.
- O recorte do enunciado exige regra diferente para súmulas diferentes.
- O PDF não traz as canceladas e não há outra fonte oficial sem bloqueio para elas.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, só com o PDF sintético, sem rede.
2. Teste: o PDF sintético gera o número esperado de enunciados, versões e eventos `COLETA`; uma segunda execução não grava nada.
3. Teste: o enunciado extraído do PDF sintético é igual ao texto inventado que o gerou, incluindo um enunciado com quebra de linha e outro que atravessa duas páginas.
4. Teste: salto de numeração registrado uma única vez em duas execuções.
5. Teste: a fonte de temas continua passando depois da mudança da função de evento para `registro.py`.
6. **Coleta real:** contagens; total e maior número; literais de situação; saltos; três enunciados reais comparados, no relatório, com o que o PDF mostra na tela.
7. Segunda coleta real com 0 enunciados, 0 versões, 0 eventos e 0 saltos novos.
8. Fechamento pelo `scripts/fechar_tarefa.sh`, código e depois documentos.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. A fase 1 baixa o PDF real uma vez (`--inspecionar` ou leitura equivalente) e mostra:

- número de páginas e se há camada de texto;
- o texto extraído de três súmulas, uma delas atravessando página, e a regra de recorte proposta;
- elementos que se repetem por página;
- se há canceladas;
- total e maior número.

A fase 1 espera o OK do dono.

## Recomendação de execução

**Claude Opus 5.5.** Primeira fonte em PDF. A regra de extração fixa é a que vai se repetir em vários tribunais que só publicam súmulas em PDF.
