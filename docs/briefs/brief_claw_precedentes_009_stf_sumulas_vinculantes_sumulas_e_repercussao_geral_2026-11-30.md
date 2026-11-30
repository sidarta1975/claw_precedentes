# Brief 009 — STF: súmulas vinculantes, súmulas e temas de repercussão geral

**Projeto:** `claw_precedentes` · **Data:** 2026-11-30 · **Depende de:** briefs 006 e 008

## Objetivo

Coletar do STF, por fontes oficiais, três tipos de enunciado:

| Tipo | Espécie | Identificador | Conversão para o pandora |
|---|---|---|---|
| Súmula vinculante | `SUMULA_VINCULANTE` | `STF:SUMULA_VINCULANTE:<n>` | `sumula` / `2_Sumula_Vinculante_STF` |
| Súmula | `SUMULA` | `STF:SUMULA:<n>` | `sumula` / `6_Sumula_Persuasiva_STF` |
| Tema de repercussão geral | `TEMA_RG` | `STF:TEMA_RG:<n>` | `tese` / `3_Repercussao_Geral_STF` |

Os três seguem o mesmo caminho das fontes do STJ: original guardado, texto idêntico à fonte, versões, situação, saltos e eventos. Uma segunda execução não grava nada.

## Por que

Os três estão no art. 927 do CPC (incisos II, III e IV). Com eles e com o que já existe do STJ, os dois tribunais que mais geram precedente obrigatório ficam cobertos. Pela ordem do plano (etapa 3), a fonte estruturada vem antes da leitura de página.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seções 9 (etapa 3), 10 e 12
3. `docs/execucao/execucao_brief_006_correcao_robots.md`, `execucao_brief_007.md` e `execucao_brief_008.md`
4. `src/claw_precedentes/fontes/stj_precedentes_qualificados.py` e `stj_sumulas_pdf.py`, como modelos

## Regra de acesso que este brief consolida

Vale para todas as fontes daqui em diante. Na fase 2, entra também na seção 4 do `AGENTS`.

1. **`robots.txt`:** o que ele proíbe não se acessa.
2. **Desafio anti-robô** (Cloudflare ou similar): o endereço é `AcessoBloqueado` e não se tenta de novo. Não se contorna com navegador, cookies ou outro identificador.
3. **Documento oficial público entregue sem desafio:** pode ser usado, uma leitura por coleta, mesmo que outra página do mesmo site esteja bloqueada. Esse é o caso do PDF de súmulas do STJ.
4. **Ordem de preferência das fontes:** dado estruturado oficial (CSV, XLSX ou JSON público) → página oficial → PDF oficial. Uma fonte de ordem inferior só entra quando a superior não existe ou está bloqueada. O motivo da escolha fica no relatório.

## Fontes conhecidas (não conferidas pela máquina que escreveu este brief)

- **Súmulas vinculantes:** `https://portal.stf.jus.br/jurisprudencia/sumariosumulas.asp?base=26`, com cada uma em `...&num=<n>`.
- **Súmulas:** `https://portal.stf.jus.br/jurisprudencia/sumariosumulas.asp?base=30`.
- **Teses de repercussão geral:** `https://portal.stf.jus.br/repercussaogeral/teses.asp`, que mostra "Última Atualização". A página carrega os dados por requisição de fundo (Ajax). Na fase 1, verificar se essa requisição devolve dado estruturado público.
- **Corte Aberta:** `https://portal.stf.jus.br/hotsites/corteaberta/`, com bases estatísticas para download em XLSX e CSV e dicionário de dados. Não se sabe se há base de temas de repercussão geral com tese.

## Escopo

Criar, um módulo por tipo, para cada um poder fechar ou parar sozinho:

- `src/claw_precedentes/fontes/stf_sumulas_vinculantes.py`
- `src/claw_precedentes/fontes/stf_sumulas.py`
- `src/claw_precedentes/fontes/stf_repercussao_geral.py`
- fixtures **sintéticas** em `tests/fixtures/stf/` com a estrutura da fonte real e textos inventados
- testes em `tests/fontes/`
- `docs/execucao/execucao_brief_009.md`

Alterar:

- `cli.py`: `coletar stf-sumulas-vinculantes`, `coletar stf-sumulas` e `coletar stf-repercussao-geral`, cada um com `--inspecionar`;
- `vocabularios/conversao_situacao.json`: família `STF`;
- `registro.py`: recebe `registrar_saltos`, hoje em `stj_sumulas_pdf.py`, generalizado por tribunal e espécie, sem mudar o comportamento da fonte do STJ;
- `AGENTS_claw_precedentes.md`, seção 4: a regra de acesso acima.

## Fora do escopo

- Controle concentrado (ADI, ADC, ADO, ADPF): brief próprio.
- Processos paradigma, andamentos, suspensão nacional e modulação: aparecem só como campo literal da fonte, se vierem nela, sem interpretação.
- Precedentes que deram origem a cada súmula; ligações entre súmula, tema e processo.

## Especificação

1. **Fase 1 por tipo.** Para cada um dos três tipos:
   - aplicar a regra de acesso;
   - escolher a fonte pela ordem de preferência;
   - mostrar ao dono a estrutura real (cabeçalho do CSV, HTML de três itens ou texto extraído de três itens), o total informado pela fonte e o maior número.
   
   Tipo sem fonte acessível fica `SEM_COLETA_AUTOMATICA` com a data, e os demais seguem.
2. **Texto.**
   - **Súmulas:** o enunciado, pela regra da fonte. Arquivo estruturado: o valor do campo exatamente como está. Página: `html_v1` do brief 007. PDF: `pdf_pypdf_v1` do brief 008.
   - **Temas de repercussão geral:** a tese quando fixada (`texto_tipo = TESE`); sem tese, a descrição ou questão do tema (`texto_tipo = QUESTAO`), como no STJ.
   - **Tema sem repercussão geral reconhecida:** entra também, com a tese ou a questão que a fonte mostrar e a situação literal. Ele também orienta os tribunais.
3. **Situação.** O literal vem da própria fonte, por campo, marcação ou lista oficial, nunca deduzido do texto. Os literais distintos de cada tipo vão para o relatório com a conversão proposta para `precedent_status`, que o dono aprova na fase 1.
4. **Súmula sem texto.** Súmula cancelada ou "sem efeito" que apareça sem enunciado é tratada como no brief 007, item 5: enunciado e evento `COLETA` com `"sem_texto": true`, sem versão.
5. **Campos literais.** Tudo o que a fonte trouxer de cada item vai em `campos_fonte_json` com rótulos e valores exatos: data de aprovação, publicação, órgão, processo paradigma, relator, ramo, assunto, situação, "Última Atualização" e outros.
6. **Saltos.** Pela função comum em `registro.py`, por tipo, com a explicação `não aparece em <fonte> em <data>`. Um salto já registrado não é gravado de novo.
7. **Completude.** O total lido é comparado com o total informado pela fonte, quando houver. Divergência para a coleta antes de gravar e vai para o dono.

## Quando parar e perguntar ao dono

- Total lido diferente do total informado.
- Texto que exigiria ajuste além das regras `html_v1` ou `pdf_pypdf_v1`.
- Fonte estruturada e página com conteúdo diferente para o mesmo item. Mostrar os dois e não escolher sozinho.
- Requisição de fundo (Ajax) que exija token, sessão ou parâmetro escondido. Isso conta como bloqueio.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, só com fixtures sintéticas e sem rede.
2. Para cada tipo implementado:
   - teste com fixtures: enunciados, versões, eventos e saltos esperados;
   - segunda execução sem gravação;
   - texto igual ao esperado pela regra da fonte;
   - situação literal preservada.
3. Teste: as fontes do STJ continuam passando depois de `registrar_saltos` ir para `registro.py`.
4. **Coleta real, por tipo:**
   - contagens;
   - total informado e total lido;
   - maior número e saltos;
   - literais de situação;
   - três textos comparados com a fonte.
5. Segunda coleta real de cada tipo com 0 enunciados, 0 versões, 0 eventos e 0 saltos novos.
6. Fechamento pelo `scripts/fechar_tarefa.sh`: código, depois documentos (brief, relatório, `AGENTS`, `CONTEXT` e `ESTADO_ATUAL`).

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. A fase 1 cobre os três tipos e espera o OK do dono antes de qualquer código. Se só parte dos tipos tiver fonte, o dono decide na fase 1 se o brief segue só com eles.

## Recomendação de execução

**Claude Opus 5.5.** Três fontes no mesmo tribunal, com formatos possivelmente diferentes. A regra de acesso consolidada aqui vale para todos os tribunais seguintes.
