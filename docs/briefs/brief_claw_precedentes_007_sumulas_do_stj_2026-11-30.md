# Brief 007 — Segunda fatia: súmulas do STJ

**Projeto:** `claw_precedentes` · **Data:** 2026-11-30 · **Depende de:** brief 006 (fechado em 602b9f2 e 353fe85)

## Objetivo

Coletar todas as súmulas do STJ, em vigor e canceladas, pela página oficial de súmulas, e gravá-las com o mesmo caminho da primeira fatia: original guardado, texto idêntico à fonte, versões, situação e eventos. Uma segunda execução não grava nada.

É a primeira fonte do projeto lida em página HTML, e não em arquivo de dados.

## Por que

As súmulas do STJ estão no art. 927, IV, do CPC e são o tipo de enunciado mais citado nas peças. O portal de dados abertos do STJ não tem conjunto de súmulas (conferido em 30/11/2026: 22 conjuntos, nenhum de súmulas). A fonte oficial é a página de súmulas da Secretaria de Jurisprudência.

O que se construir aqui serve de modelo para as demais fontes em página: súmulas do STF, do TST e dos tribunais regionais.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seções 5, 10 e 12
3. `docs/contrato_identificador_v1.md`
4. `docs/execucao/execucao_brief_006_correcao_robots.md` e `docs/execucao/execucao_brief_006_correcao_eventos.md`, para reaproveitar a leitura de HTML, o Crawl-Delay e a regra de não repetir evento
5. `src/claw_precedentes/fontes/stj_precedentes_qualificados.py`, como modelo

## A fonte, conferida em 30/11/2026

- **Página de súmulas:** `https://scon.stj.jus.br/SCON/sumstj/`. Oferece três listas: "Apenas súmulas em vigor", "Apenas súmulas canceladas" e "Todas as súmulas".
- **Listagem:** `https://scon.stj.jus.br/SCON/sumstj/toc.jsp`. Informa o total ("676 súmulas encontradas" em 30/11/2026) e aceita 10, 25, 50 ou 100 documentos por página (parâmetro `numDocsPagina`). Cada item traz número, ramo do direito e assunto.
- **Súmula individual:** endereços como `toc.jsp?sumula=<número>.num` e `toc.jsp?livre='<número>'.num.&O=JT`.
- **PDF dos enunciados:** `https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf`. Serve só para conferência, não como fonte do texto.
- **Não conferido daqui:** o `robots.txt` de `scon.stj.jus.br` e o HTML de cada item. A máquina usada para escrever este brief não acessa o site. Os dois são conferidos na fase 1.

## Escopo

Criar:

- `src/claw_precedentes/fontes/stj_sumulas.py`
- `tests/fixtures/stj_sumulas/` com páginas HTML **sintéticas**: a estrutura copiada do HTML real, os textos inventados. Pelo menos uma página de listagem com 3 súmulas (uma cancelada), uma segunda página e, se a fase 1 mostrar que o texto vem da página individual, a página individual de cada uma.
- `tests/fontes/test_stj_sumulas.py`
- `docs/execucao/execucao_brief_007.md`

Alterar:

- `src/claw_precedentes/cli.py`, para acrescentar `coletar stj-sumulas` (com `--inspecionar`, como na fonte de temas);
- `src/claw_precedentes/vocabularios/conversao_situacao.json`, família `STJ`, com os literais de situação das súmulas;
- `src/claw_precedentes/registro.py`, para receber a função de gravar evento sem repetir, hoje dentro de `fontes/stj_precedentes_qualificados.py`. As duas fontes passam a usar a mesma função; o comportamento da fonte de temas não muda.

## Fora do escopo

- Súmulas anotadas, precedentes que deram origem à súmula e referências legislativas detalhadas, além do que a listagem ou a página individual já mostrar.
- Ligação entre súmula e tema (`sumulaOriginada` e `referenciaSumular` do `Temas.csv`): brief próprio.
- Desaparecimento e mudança de página, antes previstos para este número: passam para brief posterior.
- Classificação por IA, exportação e certificação formal.

## Especificação

1. **Acesso.** Antes de qualquer outra leitura, conferir o `robots.txt` de `scon.stj.jus.br` pelo `ClienteHttp`. Se ele proibir `/SCON/`, a fonte para com `AcessoProibido`, a execução fica como ERRO "fonte pulada" e o brief se encerra na fase 1 com o relatório. Não há caminho alternativo: nem o PDF, nem outro domínio. O Crawl-Delay, se houver, já é respeitado pelo cliente.
2. **Listagem completa.** Percorrer a lista "Todas as súmulas" com 100 itens por página até o fim. Cada página passa pela captura. O total informado pela página ("N súmulas encontradas") é guardado e comparado no fim com o número de súmulas lidas.
3. **Situação.** O valor literal vem da própria fonte, nesta ordem de preferência:
   1. a marcação de situação do item, se o HTML tiver uma (por exemplo "CANCELADA");
   2. se o item não tiver marcação, a lista oficial onde ele aparece: percorrer também a lista "Apenas súmulas canceladas" e gravar o literal `Cancelada (lista de canceladas)` nos itens dela e `Em vigor (lista de vigentes)` nos demais. Nada é deduzido do texto do enunciado.

   Os literais novos entram em `conversao_situacao.json` (família `STJ`), convertidos para `vigente` ou `cancelado`.
4. **Texto do enunciado.** O TXT é o texto do enunciado como aparece na página, só com as transformações inevitáveis da leitura de HTML, aplicadas sempre do mesmo jeito:
   - etiquetas removidas e entidades decodificadas (`&amp;` vira `&`);
   - `<br>` vira quebra de linha;
   - nenhuma outra alteração: sem cortar, sem juntar espaços, sem corrigir.

   O método fica registrado como `metodo_texto = "html_v1"` em `campos_fonte_json`. Na fase 1, mostrar o HTML de três enunciados e o texto que sai de cada um.

   Se a listagem trouxer o enunciado inteiro, ela é a fonte e não se abre página individual. Se trouxer só parte, abrir a página individual de cada súmula. Isso dá umas 680 leituras a mais, com o Crawl-Delay.
5. **Súmula cancelada sem texto.** Se uma súmula cancelada aparecer sem enunciado, grava-se o enunciado (identificador e situação) com evento `COLETA` e sem `versao_enunciado`. O evento traz `"sem_texto": true`. Não se inventa texto.
6. **Identificador:** `formar("STJ", "SUMULA", numero)`, com `texto_tipo = ENUNCIADO`. Os demais campos do item (ramo, assunto, órgão julgador, datas de julgamento e de publicação, referências, se houver) vão em `campos_fonte_json` com os rótulos exatos da página.
7. **Saltos de numeração.** Depois da coleta, todo número entre 1 e o maior número lido que não apareceu vai para `salto_numeracao`, com a explicação `não aparece na lista "Todas as súmulas" em <data>`. Um salto que já está registrado com a mesma explicação-base não é gravado de novo.
8. **Eventos de erro.** Um item que não se consegue ler vira `QUEBRA_COLETA` com `sha256_linha` do HTML do item, pela função comum do item 3 de "Alterar". Uma súmula repetida na listagem vira `DUPLICIDADE`.
9. **Inspecionar.** `coletar stj-sumulas --inspecionar` lê o `robots.txt`, a primeira página da listagem e três itens, e mostra: estrutura do item, total informado, se o enunciado vem completo na listagem e marcação de situação. Não grava no banco.
10. **Fim da coleta.** A linha de comando mostra: súmulas lidas, total informado pela página, enunciados novos, versões novas, mudanças de situação, saltos novos, eventos de erro novos e o caminho do relatório.

## Decisões que o Claude Code toma sozinho, registrando no relatório

- Seletores e leitura do HTML, desde que sigam o item 4.
- Listagem ou página individual como fonte do texto (item 4).
- Situação por marcação ou pela lista de canceladas (item 3).

## Quando parar e perguntar ao dono

- `robots.txt` proíbe o acesso.
- Total lido diferente do total informado pela página.
- Enunciado que só existe em imagem ou PDF.
- Qualquer caso em que seguir exigiria alterar o texto além do item 4.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, só com fixtures sintéticas e sem rede.
2. Teste: as fixtures geram o número esperado de enunciados, versões e eventos `COLETA`, com a cancelada marcada como tal. Uma segunda execução não grava nada.
3. Teste: o TXT de cada súmula é igual ao texto esperado pela regra do item 4, inclusive com `&amp;` e `<br>`.
4. Teste: um salto de numeração nas fixtures vai para `salto_numeracao` uma única vez em duas execuções.
5. Teste: a fonte de temas continua passando nos seus testes depois de mudar a função de evento sem repetir para `registro.py`.
6. **Coleta real:** total lido igual ao total informado pela página; contagens no relatório; lista dos literais de situação; lista de saltos.
7. Uma segunda coleta real grava 0 enunciados, 0 versões, 0 eventos e 0 saltos novos.
8. Fechamento pelo `scripts/fechar_tarefa.sh`, código e depois documentos.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. A fase 1 inclui `--inspecionar` real, ou as mesmas leituras feitas à mão dentro das regras de acesso, e mostra o `robots.txt`, o HTML de três itens, o total informado e a decisão sobre a fonte do texto. A fase 1 espera o OK do dono.

## Recomendação de execução

**Claude Opus 5.5.** É a primeira fonte em página HTML. A regra do texto, igual à fonte e sempre do mesmo jeito, é o que vai se repetir em todos os tribunais.
