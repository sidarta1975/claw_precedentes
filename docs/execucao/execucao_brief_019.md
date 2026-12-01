# Execução do brief 019 — Onda 6: Tribunais de Justiça de médio porte

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:**

| Tribunal | Súmulas | IRDR | IAC |
|---|---|---|---|
| **TJSC** | **68** (7 revogadas) | parada (PDF em tabela) | parada (PDF em tabela) |
| **TJBA** | **17** (2 canceladas) | sem coleta (formulário de consulta) | idem |
| TJGO | `SEM_COLETA_AUTOMATICA` (desafio anti-robô) | idem | idem |
| TJPE | `SEM_COLETA_AUTOMATICA` (`robots.txt` proíbe tudo) | idem | idem |
| **TJDFT** | **29** | **22** (18 com tese) | **1** |
| **TJCE** | **72** (7 canceladas) | sem coleta (só imagens) | não publicado |
| TJES | parada (PDF em tabela) | parada (PDF em tabela) | parada (PDF em tabela) |
| TJMT | só súmulas do Conselho da Magistratura (administrativas) | pendência técnica (API GraphQL) | idem |
| **TJMS** | **4** | **21** | **1** |
| TJPA | pendência técnica (portal montado por JavaScript) | idem | idem |
| TJMA | `SEM_COLETA_AUTOMATICA` (Cloudflare Turnstile) | pendência técnica (texto fora do HTML) | idem |

- **Total coletado:** 235 enunciados de 5 tribunais.
- **Coletas e conferência:** a segunda coleta foi zerada em todas as fontes, e três textos de cada fonte foram conferidos por um segundo método.
- **Gate:** verde (379 testes).
- **Nível:** `CERTIFICADO_COM_RESSALVAS`.
- **Banco depois do brief:** 9.079 enunciados, 8.985 versões, 11.364 eventos e 169 saltos.

| Commit | Conteúdo |
|---|---|
| `eeec174` | módulo genérico de tabela de súmulas e súmulas da TJSC |
| `af32d09` | súmulas da TJBA |
| `72f0994` | TJDFT (súmulas, IRDR e IAC); módulo de súmulas em blocos generalizado |
| `1c84507` | súmulas da TJCE; PDF com capa sem texto |
| `13192c1` | súmulas da TJMS; opções do módulo de tabela |
| `d3856aa` | IRDR e IAC da TJMS |
| `01b1d50` | fontes sem coleta em `certificacao.json` 1.4 |

## Fase 1 — Levantamento

### Ordem e Painel Justiça em Números

Mantive a ordem do roteiro. O Painel Justiça em Números do CNJ é um painel Qlik montado por script, e não dá para lê-lo com o cliente do projeto sem navegador. Por isso a ordem não foi confirmada por ele (decisão 1).

### Grupos por estrutura técnica (padrão, item 1.4)

O grupo de cada fonte fica registrado na tabela `fonte`, pela coluna `solucao_tecnica`, e pelo módulo comum que a lê.

| Grupo | Tribunais | Módulo |
|---|---|---|
| Tabela HTML de súmulas (número e teor) | TJSC, TJMS | `tabela_sumulas` |
| Blocos HTML "título + parágrafos" de súmulas | TJDFT (e TRF2/TRU2) | `trf2_paginas_sumulas` |
| Blocos HTML estruturados (`div.sumula`) | TJBA | `tjba_sumulas` |
| Página de temas com rótulos (h2 + parágrafos) | TJDFT IRDR e IAC | `tjdft_temas` |
| Cartões de temas e tabela de distribuição | TJMS IRDR e IAC | `tjms_temas` |
| PDF comentado | TJCE súmulas | `tjce_sumulas` |
| PDF em tabela de várias colunas | TJSC IRDR e IAC; TJES súmulas, IRDR e IAC | parada |
| Formulário ou aplicativo JavaScript | TJBA IRDR e IAC; TJMT; TJPA | pendência técnica |
| Bloqueio | TJGO (anti-robô); TJPE (`robots.txt`); TJMA súmulas (Turnstile) | — |

### Fontes escolhidas

| Fonte | Endereço | Por quê |
|---|---|---|
| TJSC súmulas | `/web/jurisprudencia/sumulas-do-tjsc` | tabela HTML oficial; cada súmula também tem PDF próprio |
| TJBA súmulas | `/nugep/sumulas/` | blocos HTML com situação e órgão |
| TJDFT súmulas | `/consultas/jurisprudencia/sumulas/sumulas-do-tjdft` | HTML oficial |
| TJDFT IRDR e IAC | `/irdr/irdrs-admitidos` e `/irdr/iacs-admitidos` | têm questão e tese. O XLSX oficial ("lista completa") tem preferência pela regra 4.8.4, mas não traz tese nem número de tema dos inadmitidos (decisão 2). |
| TJCE súmulas | PDF `SUMULAS-<ano>.pdf`, ligado no portal | única publicação das súmulas |
| TJMS súmulas | `/sumulas` | tabela HTML oficial |
| TJMS IRDR e IAC | `/nugepnac/irdr` e `/nugepnac/iac` | cartões com questão; situação na tabela de distribuição |

## Parada — PDF em tabela de várias colunas (`AGENTS` 7.1, item 3)

Vale para os IRDR e IAC da TJSC, para as súmulas, IRDR e IAC da TJES e para os IRDR e IAC do TRF2 (brief 018).

**O problema:**
- Os únicos documentos publicados são PDFs com uma tabela por página (tema, processo, questão, situação, delimitação, órgão, relator, tese, matéria).
- O `pypdf` entrega as colunas em sequência, sem marcar onde uma termina e a outra começa. Às vezes põe colunas diferentes na mesma linha.
- Separar questão, tese e referência legislativa exigiria ler a posição de cada linha na página, o que fica fora de `pdf_pypdf_v1`.

**Pergunta ao dono:** como coletar esses PDFs?
- (a) Aprovar uma regra de extração por posição (por exemplo, o modo `layout` do `pypdf` ou as coordenadas de cada trecho), testada em todos os itens de cada PDF.
- (b) Coletar só número, processo e situação, sem texto, até haver regra.
- (c) Esperar a conferência com o Pangea/BNP do CNJ (brief 032).

## Fase 2 — Crítica

- **Regras próprias** (decisão 2 do dono, opção c), todas determinísticas e testadas nos itens reais:
  - `tjdft_v1`;
  - `tjce_v1`;
  - corte do teor da TJMS na primeira linha em branco.
- **Espécie e nível.** Nenhuma espécie nova. `SUMULA`, `IRDR` e `IAC` da família TJ já tinham conversão.
- **Turmas recursais.** Os enunciados de turmas recursais não foram coletados neste brief (decisão 5).
- **Ponto corrigido 1:** um prefixo "revogada" → `revogado` entrou por engano na tabela de situação. `revogado` não existe em `precedent_status`; retirei antes do fechamento. O literal "Revogada" já convertia para `cancelado`.
- **Ponto corrigido 2:** a TJMA respondeu 403 com o desafio Cloudflare Turnstile no corpo, sem o cabeçalho que o cliente reconhece. Tratei como bloqueio e não insisti.

## Fase 3 — Implementação

| Arquivo | Conteúdo |
|---|---|
| `fontes/tabela_sumulas.py` (novo) | tabela HTML "Súmula n (marca)" e teor; opções `rotulo_primeira_linha` e `corte_linha_em_branco` |
| `fontes/tjsc_sumulas.py`, `fontes/tjms_sumulas.py` | configurações da tabela |
| `fontes/tjba_sumulas.py` | blocos `div.sumula` |
| `fontes/trf2_paginas_sumulas.py` | generalizado: corpo `parent-fieldname-text`, marca entre parênteses no título, nota com rótulo em itálico |
| `fontes/tjdft_sumulas.py`, `tjdft_temas.py`, `tjdft_irdr.py`, `tjdft_iac.py` | TJDFT |
| `fontes/tjce_sumulas.py` | regra `tjce_v1` |
| `fontes/tjms_temas.py`, `tjms_irdr.py`, `tjms_iac.py` | TJMS |
| `extracao_pdf.py` | `textos_das_paginas(..., permitir_vazias=False)`; a TJCE aceita página vazia só antes da primeira súmula (capa) |
| `vocabularios/conversao_situacao.json` | 1.20 → 1.26: frases de "sem marca" de cada fonte; prefixos TJ "vigente", "suspenso", "cancelada", "alterada", "antiga súmula" |
| `vocabularios/certificacao.json` | 1.3 → 1.4 |
| `cli.py` | 11 fontes novas no `coletar` e no `coletar todas` |

**Regra `tjce_v1`:**
- **Títulos:** só as linhas que são exatamente "Súmula n"; as do sumário, com pontilhado, ficam de fora.
- **Cortes:** saem as linhas de cabeçalho e o número de página.
- **Verbete:** vai até a primeira linha "Precedente(s)", "Referência(s)", "Observação", "Aplicação da Súmula", "Jurisprudência" ou "Temas correlatos".
- **Marca:** o parêntese inicial "(Cancelada …)", e o ponto que às vezes o segue, vira a situação.
- **Aprovação:** o parêntese "(Aprovada em …)" faz parte do verbete e fica.
- **Conferência:** todos os 72 verbetes terminam no parêntese de aprovação.

## Fase 4 — Testes

| Arquivo | Testes |
|---|---|
| `tests/fontes/test_tabela_sumulas.py` | 5 (TJSC e TJMS) |
| `tests/fontes/test_tjba.py` | 4 |
| `tests/fontes/test_tjdft.py` | 5 |
| `tests/fontes/test_tjce.py` | 4 (PDF sintético com capa vazia) |
| `tests/fontes/test_tjms_temas.py` | 3 |

Os testes do TRF2 e da TRU2 continuam passando com o módulo generalizado.

## Fase 5 — Certificação

**Gate:** `379 passed`, `GATE VERDE`.

| Fonte | Lidos | Saltos | Sem texto | 2ª coleta | Conferência (método) |
|---|---|---|---|---|---|
| `tjsc-sumulas` | 68 | 0 | 0 | zerada | 68, 10, 1 (`textutil`) |
| `tjba-sumulas` | 17 | 0 | 0 | zerada | 1, 9, 17 (`textutil`) |
| `tjdft-sumulas` | 29 | 0 | 0 | zerada | 1, 16, 29 (`textutil`) |
| `tjdft-irdr` | 22 | 0 | 0 | zerada | 21, 3, 4 (`textutil`) |
| `tjdft-iac` | 1 | 0 | 0 | zerada | 1 (`textutil`) |
| `tjce-sumulas` | 72 | 0 | 0 | zerada | 1, 45, 72 (PDFKit) |
| `tjms-sumulas` | 4 | 0 | 0 | zerada | 1, 3, 4 (`textutil`) |
| `tjms-irdr` | 21 | 0 | 0 | zerada | 1, 19 (`textutil`) |
| `tjms-iac` | 1 | 0 | 0 | zerada | 1 (`textutil`) |

**Situações e conversão:**

| Fonte | Literal | Convertida |
|---|---|---|
| TJSC | "Revogada" | `cancelado` |
| TJSC | sem marca | `vigente` |
| TJBA | "Vigente" | `vigente` |
| TJBA | "Cancelado" | `cancelado` |
| TJDFT súmulas | "cancelada" | `cancelado` |
| TJDFT súmulas | "alterada …" | `alterado` |
| TJDFT súmulas | "antiga súmula 1" | `vigente` |
| TJDFT súmulas | sem marca | `vigente` |
| TJDFT IRDR | "Trânsito em Julgado", "Acórdão de Mérito Publicado…" | `vigente` |
| TJDFT IRDR | "Admitido" | `afetado` |
| TJDFT IRDR | "Suspenso" | `suspenso` |
| TJDFT IRDR | "Prejudicado (…)" | sem conversão |
| TJCE | "(Cancelada …)" | `cancelado` |
| TJCE | sem marca | `vigente` |
| TJMS súmulas | sem marca | `vigente` |
| TJMS IRDR e IAC | "Encerrado (B)" (situação do processo na distribuição) | sem conversão |

## Pendências

- **Parada:** PDF em tabela (TJSC, TJES e TRF2).
- **Pendências técnicas, sem bloqueio:**
  - TJMT: API GraphQL do portal do NUGEPNAC;
  - TJPA: portal montado por JavaScript;
  - TJBA: IRDR e IAC só por formulário de consulta;
  - TJMA: IRDR com texto fora do HTML;
  - TJCE: IRDR só em imagem, o que exigiria OCR.
- **Não coletado:** súmulas dos Juizados Especiais da TJDFT e "Livro de Súmulas" da TJDFT. Ficam para o brief de turmas e juizados.
- **TJMS:** o PDF de cada tema pode ter a tese; hoje o texto é a questão do cartão.

## Decisões tomadas sem o dono

1. **Ordem do roteiro mantida sem o Painel Justiça em Números.** O painel não é legível sem navegador.
2. **TJDFT pelas páginas HTML, e não pelo XLSX.** O XLSX oficial lista todos os incidentes, inclusive os inadmitidos, mas não traz tese, e só os admitidos têm número de tema. As páginas trazem os 22 IRDR e o IAC numerados, com questão e tese. Fiz um leitor de XLSX só para o levantamento, sem dependência nova.
3. **TJMS:**
   - o texto é a questão do cartão (`QUESTAO`);
   - a situação vem da tabela de distribuição, cruzada pelo número do processo (mesmo literal, sufixo "(1)" incluído);
   - "Encerrado (B)" fica sem conversão, porque descreve o processo e não o precedente.
4. **TJMS súmulas:** o teor vai até a primeira linha em branco da célula; o incidente de origem que vem depois vai para `depois_do_texto`. A mesma separação estrutural da regra da Turma de Uniformização do TJSC.
5. **Turmas recursais e juizados fora deste brief.** O brief pede súmulas, IRDR e IAC; enunciados de turmas ficam para um brief próprio, em todos os tribunais de uma vez.
6. **`extracao_pdf.textos_das_paginas` ganhou `permitir_vazias`,** desligado por padrão. Só a TJCE usa, e só aceita página vazia antes da primeira súmula.
7. **Súmulas do Conselho da Magistratura da TJMT não coletadas,** porque são de órgão administrativo.
8. **Na TJMA não insisti depois do Turnstile.** Também não usei o hotsite como caminho alternativo para as súmulas.
