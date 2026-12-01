# Retomada das paradas dos briefs 013 a 017 — decisões do dono de 2026-12-01

Este relatório aplica as cinco decisões do dono sobre as paradas da fila. Os relatórios de cada brief (013, 014, 016 e 017) apontam para cá.

## Resultado

| Decisão | O que foi feito | Commit |
|---|---|---|
| 5. TJSP: versões erradas | 16 eventos `REVISAO_HUMANA` ("erro de extração corrigido", com o id da versão correta) pelo novo comando `marcar-erro-extracao` | `076a35f` |
| 3. `ENUNCIADO` por órgão | `especie.json` 1.1 (`ENUNCIADO` com `numera_por_orgao: true`); contrato do identificador 1.1; teste | `076a35f` |
| 4. TJRJ com `truststore` | o cliente usa o repositório de certificados do sistema, sempre verificando (`CERT_REQUIRED`, `check_hostname`); o TJRJ passou a responder | `076a35f` |
| 1. Pangea do TRT4 | módulo `fontes/pangea.py` e comando `coletar-pangea <órgão> <espécie>`; 17 pares coletados e 3 conferidos contra a página oficial | `ca5f446` |
| 2. Páginas irregulares | IRDR do TJPR por regra própria (`tjpr_v1`); TRT2, TRT3 e teses do TRT15 pelo Pangea, porque nenhuma regra única cobre os itens | `ca5f446`, `c8e1650` |
| 3 (aplicação) | questões de ordem da TNU (`TNU:ENUNCIADO:QO:<n>`) e súmulas da Turma de Uniformização do TJSP (`TJSP:ENUNCIADO:TURMAUNIF:<n>`) | `c8e1650` |
| 4 (aplicação) | IRDR e IAC do TJRJ pela API pública do Portal do Conhecimento | `ca5f446` |

Gate verde no último fechamento (314 testes). Banco depois da retomada: 8.499 enunciados, 8.407 versões, 10.773 eventos e 168 saltos.

## Decisão 5 — TJSP

- **Versões marcadas:** 7028, 7029, 7030, 7031, 7035, 7042, 7064, 7067, 7069, 7071, 7076, 7078, 7079, 7084, 7085 e 7089.
- **Evento:** cada uma recebeu um `REVISAO_HUMANA` com `versao_id_errada` e `versao_id_correta`.
- **Recusas:** a função não grava duas vezes e recusa pares de enunciados diferentes ou com a versão correta anterior à errada.
- **Exportação:** o brief 029 deve ignorar as versões com esse evento. Isso fica registrado no CONTEXT, para quando o 029 for executado.

## Decisão 3 — `ENUNCIADO` por órgão

- **Formato:** `TRIBUNAL:ENUNCIADO:ORGAO:NUMERO`.
- **Identificadores antigos:** nenhum muda, porque não havia `ENUNCIADO` no banco antes da versão 1.1.
- **Espécie:** `conversao_especie.json` 1.7 inclui `ENUNCIADO` / `TNU` e `ENUNCIADO` / `TJ`, com o tipo `enunciado` e sem nível, como no padrão (item 5).
- **Questões de ordem da TNU** (`questoesdeordem.php`):
  - 59 itens, de 1 a 59, sem saltos;
  - regra `tnu_qo_v1`: a nota começa no primeiro marcador de nota ("(Aprovada", "(*)", "(Precedentes:", "@@Deliberação", "Aprovada" depois de ponto e outros); as 4 questões sem nota (28, 30, 31 e 34) ficam inteiras;
  - situação: CANCELADA ou ALTERADA, pela publicação;
  - segunda coleta zerada; os itens 1, 23 e 59 conferem com o HTML original.
- **Súmulas da Turma de Uniformização do TJSP** (`SumulasTurmaUniformizacao.pdf`):
  - 10 súmulas: 7 com texto e 3 revogadas;
  - regra `tjsp_tu_v1`: corpo até "PRECEDENTES"; "Revogada" fica sem texto; "Nova redação." usa o texto depois de "Nova redação:";
  - a súmula 4 é publicada sem fechar as aspas, e o PDFKit confirma;
  - segunda coleta zerada; os itens 1, 4 e 10 estão no texto do PDFKit.
- **Outras turmas** (enunciados de colégios recursais e turmas dos TJs): entram nos briefs das ondas seguintes.

## Decisão 4 — TJRJ

- **Acesso:** com o `truststore`, o `robots.txt` foi lido. Ele proíbe só três caminhos sem relação com precedentes.
- **Fonte:** o "Portal dos Precedentes" usa a API `www3.tjrj.jus.br/PortalConhecimento/api/precedentes/obterPrecedentes<Irdr|Iac>?texto=`, em JSON público e sem sessão. O `robots.txt` de `www3` responde 404, o que conta como ausente.
- **IRDR:** 56 itens, 1 sem texto, 2 saltos.
- **IAC:** 10 itens, 1 salto.
- **Texto:** `TeseFirmada` (`TESE`); vazia, `Questao` (`QUESTAO`).
- **Conferência:** IRDR 2 e 30 e IAC 1 iguais ao JSON.
- **Súmulas do TJRJ:** não encontrei a página nas páginas lidas. Ficam pendentes.

## Decisão 1 — Pangea do TRT4

**Acesso:**
- O `robots.txt` do Pangea devolve a própria página da aplicação (HTML, sem regras), o que conta como ausente.
- A pesquisa é `POST /api/documentos/pesquisa`, pública, sem sessão nem login, com `resultadoCompleto` e `cancelados`.
- O cliente ganhou `postar_json`, com as mesmas regras do GET.

**Cobertura:** o Pangea tem o STF, o STJ, o TST e os 24 TRTs. Não tem TJs nem TRFs, então o RUPE do TJMG continua sem fonte.

| Órgão | Súmulas | Teses (TJP) | IRDR | IAC | Motivo |
|---|---|---|---|---|---|
| TRT1 | 69 | 13 | 37 | 3 | `robots.txt` do portal responde 403 |
| TRT2 | 80 | 25 | 46 | 10 | página irregular; IRDR e IAC em Power BI |
| TRT3 | 73 | 23 | 52 | 1 | página irregular |
| TRT4 | conferência | conferência | 42 | 4 | IRDR e IAC no `precedentesWeb` (JSF) |
| TRT15 | conferência | 10 | 27 | 1 | teses só dentro dos PDFs de resolução; `pje.trt15/robots.txt` 403 |

- **Segunda rodada:** zerada nos 17 pares gravados.
- **Saltos:** 2, ambos no TRT15 (IRDR e IAC).
- **Texto:**
  - campo `tese` do Pangea, por `html_v1` mais pontas;
  - IRDR e IAC sem tese ficam com a `questao`;
  - o documento inteiro do Pangea, menos o `highlight`, vai para `campos_fonte_json.documento_pangea`, com `origem: Pangea`.
- **Nível:** `CERTIFICADO_COM_RESSALVAS`.

**Conferência com a página oficial, que prevalece:**

| Par | Iguais | `DIVERGENCIA` |
|---|---|---|
| TRT4 súmulas | 139 | 3 (61, 93 e 139) |
| TRT4 teses | 9 | 0 |
| TRT15 súmulas | 19 | 101 |

- No TRT15, as 101 divergências são tipográficas: a página oficial põe o verbete entre aspas curvas (“ ”), e o Pangea não. O Pangea também tem 120 súmulas, contra 146 no PDF oficial, provavelmente sem as canceladas.
- Os textos oficiais não mudaram; só os eventos foram gravados.

**Conferência por segundo método:** TRT2 súmula 1, TRT1 IRDR 5 e TRT3 tese 2, lidos direto do JSON guardado, são iguais.

**Conversões (família `TRT`):** prefixos novos para os literais do Pangea:
- "sem revogação expressa", "resolução administrativa", "republicada", "retificada", "tese firmada" ou "fixada", "transitado" ou "transitou em julgado", "acórdão publicado" e "mérito julgado" → `vigente`;
- "admitido", "instaurado", "acórdão de admissibilidade" e "pendente de julgamento" → `afetado`;
- "suspenso" → `suspenso`;
- "cancelado" e "tese cancelada" → `cancelado`.

Ficam sem conversão: não admitido, indeferido liminarmente, extinto, prejudicado, os que começam por data e "modulados os efeitos".

## Decisão 2 — páginas irregulares

| Fonte | Regra única possível? | Resultado |
|---|---|---|
| IRDR do TJPR | sim (`tjpr_v1`) | 61 itens: 33 teses, 20 questões e 8 só com "Decisão" (sem texto); bloco literal em `campos_fonte_json.bloco`; método `html_v1+tjpr_v1`; segunda coleta zerada; os itens 1, 19 e 55 estão no HTML original |
| Súmulas e teses do TRT2 | não: 2 a 7 segmentos por parágrafo, marca de cancelamento no meio do texto, rótulos fora do padrão nas súmulas 4, 5 e 35 | Pangea (b) |
| Súmulas e teses do TRT3 | não: 11 formas nas súmulas e 8 nas teses | Pangea (b) |
| Teses do TRT15 | não: cada tese está num PDF de resolução diferente, com o resto do ato | Pangea (b) |

**Regra `tjpr_v1`:**
- **Item:** começa no cabeçalho com link "IRDR n - SITUAÇÃO".
- **Rótulos:** "Tese fixada:", "Questão (ora) submetida a julgamento:" ou "Decisão (do TJPR):", sozinhos ou com o texto na mesma linha.
- **Fim do conteúdo:**
  - outro rótulo;
  - parágrafo em vermelho;
  - parágrafo que começa por "NPU", "Número físico" ou "Obs";
  - frase solta de situação.
- **Conferência:** testada nos 61 itens, sem vazamento de status nem de observação no texto.
- **Situações (família `TJ`):** "julgado" e "transitou em julgado" → `vigente`. "Transitado em julgado - perda de objeto" e "- IRDR não conhecido" ficam sem conversão, como prejudicado.

## Decisões tomadas sem o dono

1. **`truststore` para todos os domínios.** O dono pediu para o TJRJ. Um único contexto TLS, sempre verificando, é mais simples e não reduz a segurança.
2. **DIVERGENCIA por contenção.** Só se grava `DIVERGENCIA` quando o texto oficial, sem diferença de espaços, não está contido no texto do Pangea. O Pangea às vezes inclui o título junto com o verbete.
3. **Questões de ordem pela lista.** Não pedi as páginas de detalhe, para ter uma fonte só (um pedido) e evitar divergência entre fontes.
4. **Órgão da Turma de Uniformização do TJSP:** `TURMAUNIF`.
5. **Divergências do TRT15 (aspas curvas):** registradas como reais, sem tratamento especial.
