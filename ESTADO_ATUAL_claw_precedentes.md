# ESTADO ATUAL — claw_precedentes

**Versão:** 4 · **Data:** 2026-12-01 · **Medido em:** 2026-12-01

## 1. O que o software faz

Coleta temas e súmulas do STJ e súmulas vinculantes, súmulas e teses de repercussão geral do STF, e guarda cada texto e cada mudança de situação com histórico permanente. Vai coletar, guardar com histórico e certificar as súmulas, teses e orientações de todos os tribunais brasileiros, e entregar os dados a qualquer projeto em contrato versionado, no padrão de dados do `pandora_96`.

## 2. O que existe

| Peça | Onde está | Estado | Medição |
|---|---|---|---|
| Plano versão 4 | `docs/plano_claw_precedentes_v4_2026-11-28.md` | aguardando deliberação do comitê | — |
| Briefs 001 a 031 (exceto 026) | `docs/briefs/` | executados (007 encerrado na fase 1; 018 e 019 com parada: PDF em tabela) | 401 testes, GATE VERDE |
| Banco append-only | `src/claw_precedentes/banco/` | pronto | — |
| Contrato do identificador | `docs/contrato_identificador_v1.md` | versão 1.1 | — |
| Memória dos sites (brief 027) | `registro.py`: `conferir_estrutura`, `fechar_memoria` | pronto em todas as fontes | 2 rodadas reais, 0 eventos falsos |
| Comando `situacao` (brief 028) | `src/claw_precedentes/situacao.py` | pronto, só leitura | JSON em `dados/relatorios/` |
| Classificação por IA (brief 031) | `classificacao.py`, `ia/`; `classificar amostra \| acervo` | pronto; parado na amostra (concordância 62%) | 48 classificações de amostra |
| Exportação (brief 029) | `exportacao.py`; `exportar canonico`, `exportar pandora-96`; `docs/contrato_exportacao_v1.md` | pronto; importação real pelo pandora_96 aguarda os briefs 080 a 086 dele | 10.444 enunciados na canônica; 9.465 TXT para o pandora_96 |
| Cópia de segurança (brief 028) | `src/claw_precedentes/copia.py`; `copia-seguranca`, `restaurar-copia` | pronto; recusa sem `destino_copia` | prova real em pasta temporária: 9.804 arquivos conferidos |
| `coletar todas` e coleta semanal (brief 030) | `cli.py`; `scripts/coleta_semanal.sh`; `config/launchd/…plist.exemplo` | pronto; LaunchAgent não instalado (instalação do dono) | rodada real: 48 fontes, 0 falhas, 1h04min |
| Repositório | `github.com/sidarta1975/claw_precedentes` | `main` igual a `origin/main` | — |

### Acervo coletado (coletas reais de 2026-11-30)

| Tribunal | Espécie | Fonte | Enunciados | Saltos | Nível |
|---|---|---|---|---|---|
| STJ | temas (repetitivo, IAC, controvérsia, SIRDR, PUIL) | dados abertos, `Temas.csv` | 2.363 | — | coletado |
| STJ | súmulas | PDF oficial de enunciados | 676 | 0 | coletado |
| STJ | súmulas | página oficial | — | — | `SEM_COLETA_AUTOMATICA` (Cloudflare) |
| STF | súmulas vinculantes | página oficial | 63 | 0 | coletado |
| STF | súmulas | página oficial | 736 | 0 | coletado |
| STF | temas de repercussão geral com tese | JSON da página de teses | 1.292 | 163 (temas sem tese) | coletado |
| TST | súmulas | Livro de Súmulas, OJs e PNs (RTF oficial, 26/09/2025) | 463 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | OJs (Pleno 13, SBDI-1 421, SBDI-1T 79, SBDI-2 158, SDC 38) | idem | 709 (67 canceladas sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | precedentes normativos | idem | 120 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | IRR, IAC e IRDR | páginas do NUGEPAC | — | — | `SEM_COLETA_AUTOMATICA` em 2026-11-30 (bloqueio após 37 pedidos); nova tentativa única prevista |
| TSE | súmulas | página oficial e PDF em `www.tse.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-11-30 (`robots.txt` responde 403, Akamai); releitura única prevista |
| STM | súmulas | página oficial (`www.stm.jus.br/processos/sumulas`) | 18 (6 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` (selo "Expirado"; conferir com Pangea/BNP) |
| STM | temas repetitivos, IRDR, IAC | — | — | — | não encontrados em fonte permitida (`jurisprudencia.stm.jus.br` proíbe tudo) |
| TNU | súmulas | lista e página de cada súmula (CJF) | 89 (11 canceladas, 4 alteradas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TNU | temas representativos | coleção oficial do CJF | 402 (382 com tese) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | súmulas | PDF oficial (16/09/2025) | 165 (4 revogadas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | IRDR | lista e páginas do NUGEPNAC | 64 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | IAC | lista e páginas do NUGEPNAC | 6 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | súmulas | página oficial | 136 (5 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | IRDR | lista oficial | 38 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | IAC | lista oficial | 13 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF3 | todos | `www.trf3.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (tempo esgotado) |
| TRF1 | todos | `www.trf1.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt proíbe) |
| TRT4 | súmulas | página oficial | 142 (35 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT4 | teses jurídicas prevalecentes | página oficial | 9 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT1 | súmulas, teses, IRDR, IAC | Pangea do TRT4 (portal com robots.txt 403) | 69, 13, 37, 3 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT2 | súmulas, teses, IRDR, IAC | Pangea do TRT4 | 80, 25, 46, 10 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT15 | súmulas | PDF oficial (versão compilada 15/06/2026) | 146 (25 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT3 | súmulas, teses, IRDR, IAC | Pangea do TRT4 | 73, 23, 52, 1 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT4 | IRDR, IAC | Pangea do TRT4 | 42, 4 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT15 | teses, IRDR, IAC | Pangea do TRT4 | 10, 27, 1 | 2 | `CERTIFICADO_COM_RESSALVAS` |
| TNU | questões de ordem (`ENUNCIADO:QO`) | lista oficial | 59 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | súmulas da Turma de Uniformização (`ENUNCIADO:TURMAUNIF`) | PDF oficial | 10 (3 revogadas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJMG | súmulas | PDF oficial (nov/2026) | 93 (10 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | IRDR | página de temas admitidos | 38 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | IAC | página de temas admitidos | 6 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | súmulas | PDF em /static/ | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt) |
| TJRJ | IRDR, IAC | API do Portal do Conhecimento | 56, 10 | 3 | `CERTIFICADO_COM_RESSALVAS` |
| TJPR | IRDR | página de IRDR admitidos (regra tjpr_v1) | 61 (8 sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF6 | IRDR | tabela do NUGEPNAC (identificador: número do processo) | 2 | — | `CERTIFICADO_COM_RESSALVAS` |
| TRF6 | IAC | tabela do NUGEPNAC (numeração oficial) | 5 | 1 | `CERTIFICADO_COM_RESSALVAS` |
| TRF5 | IRDR | PDF de levantamento (regra trf5_v1; número do processo) | 33 | — | `CERTIFICADO_COM_RESSALVAS` |
| TRF5 | IAC | PDF de levantamento (regra trf5_v1) | 3 (1 sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF2 | súmulas | página oficial | 62 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF2 | IRDR, IAC | PDFs de controle | — | — | parada do brief 018 (campos fora de ordem no PDF) |
| TRU2 | súmulas | página do TRF2 | 65 (4 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRU5 | teses | página do JEF/TRF5 (número do processo) | 156 | — | `CERTIFICADO_COM_RESSALVAS` |
| TRU6 | teses | página de teses e representativos do TRF6 | 19 (1 suspensa) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRU1, TRU3, TRU4 | súmulas e teses | sites do TRF1, TRF3 e TRF4 | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt, sem resposta, robots.txt) |
| TRT09, TRT05, TRT12, TRT06, TRT18, TRT10, TRT07, TRT08 | súmulas, teses, IRDR, IAC | Pangea do TRT4 (teses do TRT6 pela página oficial) | 851 + 3 | 10 | `CERTIFICADO_COM_RESSALVAS` |
| TJPB, TJAM | IRDR | páginas do NUGEP | 19, 11 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRN, TJSE, TJAP | todos | — | — | — | `SEM_COLETA_AUTOMATICA` (robots.txt) |
| TRT11, TRT14, TRT17, TRT19, TRT20, TRT21, TRT23, TRT24 | súmulas, teses, IRDR, IAC | Pangea do TRT4 | 309 | 11 | `CERTIFICADO_COM_RESSALVAS` |
| TRT13, TRT22 | todos | — | — | — | `SEM_COLETA_AUTOMATICA` (robots.txt) |
| TJMMG | súmulas | página oficial (regra tjmmg_v1) | 9 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TREs (27), TJMSP | — | — | — | — | `SEM_COLETA_AUTOMATICA` (robots.txt) |
| STF | temas de repercussão geral sem tese | página de cada tema | 163 (QUESTAO) | ligados aos saltos | `CERTIFICADO_COM_RESSALVAS` |
| STF | ADI, ADC, ADO, ADPF | — | — | — | `SEM_COLETA_AUTOMATICA` (sem lista oficial; Pangea/BNP) |
| TJSC | súmulas | tabela da página oficial | 68 (7 revogadas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJBA | súmulas | página do NUGEPNAC | 17 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJDFT | súmulas, IRDR, IAC | páginas oficiais (regra tjdft_v1) | 29, 22, 1 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJCE | súmulas | PDF oficial comentado (regra tjce_v1) | 72 (7 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJMS | súmulas, IRDR, IAC | páginas oficiais | 4, 21, 1 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSC, TJES | IRDR, IAC (e súmulas da TJES) | PDFs em tabela | — | — | parada do brief 019 (PDF em tabela) |
| TJGO, TJPE, TJMA (súmulas) | — | — | — | — | `SEM_COLETA_AUTOMATICA` (anti-robô, robots.txt, Turnstile) |
| TJMT, TJPA, TJBA (IRDR/IAC), TJMA (IRDR), TJCE (IRDR) | — | — | — | — | pendência técnica do brief 019 (API GraphQL, portal JS, formulário, texto fora do HTML, imagem) |

Em todas as fontes, a segunda coleta gravou 0 enunciados, 0 versões, 0 eventos e 0 saltos.

## 3. Em andamento

Fila de briefs em `docs/fila_briefs.md` (briefs 013 a 033), processada em modo automático pelo Claude Code (`AGENTS`, seção 7) com o padrão `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md` e o roteiro `docs/roteiro_tribunais_2026-12-01.md`.

## 4. Parado

| O quê | Motivo |
|---|---|
| Exportação real para o `pandora_96` | depende dos briefs 080 a 086 do `pandora_96` e do preenchimento do identificador externo nos 2.896 documentos da planilha do dono |

## 5. Decisões em vigor

- Banco próprio, só de acréscimo, independente de consumidor (2026-11-28).
- Padrão de dados e de classificação do `pandora_96` (2026-11-28).
- Identificador estável `TRIBUNAL:ESPECIE[:ORGAO]:NUMERO`, órgão em segmento próprio (2026-11-29).
- Nenhum `INSERT OR REPLACE` no código de gravação (2026-11-29).
- Modelo local igual ao do M02.4 do `pandora_96`, porta 11435, com consulta ao `porteiro` (2026-11-28).

## 6. Regras próprias do projeto

- Ver `AGENTS_claw_precedentes.md`, seção 4.

## 7. Pendências

- Decisões do dono listadas no anexo B do plano (2026-11-28).
- Destino da cópia de segurança (2026-11-28): definir `destino_copia` em `config/config.toml`; o teste real de restauração no destino aguarda isso (2026-12-01).
- Instalação do LaunchAgent da coleta semanal: comandos no relatório do brief 030 (2026-12-01).
- Tabela de situação do STJ e lista de valores de `tipoPrecedente`: preencher depois da primeira coleta real (2026-11-29).
- Súmulas do STJ: sem fonte automática; caminhos sem contornar o bloqueio são pedido ao STJ ou Pangea/BNP (2026-11-30).
- Nova tentativa única dos repetitivos do TST e releitura única do `robots.txt` do TSE, juntas, em outro dia a decidir pelo dono (2026-11-30).
- Parada dos briefs 018 e 019: PDF em tabela de várias colunas (TRF2, TJSC, TJES) — regra por posição, só dados sem texto, ou Pangea/BNP (2026-12-01).
- Súmulas do TRT6 aguardando o Pangea; conferência das súmulas dos TRTs 8, 9, 12 e 18 com as páginas oficiais (brief 020, 2026-12-01).
- Pendências do brief 022: TRT16 (súmulas em PDF; IRDR/IAC no precedentesWeb); súmulas 1 e 2 do TRT11 com número inválido no Pangea (2026-12-01).
- Pendências técnicas do brief 021: TJAL, TJPI, TJRO, TJTO, TJRR, TJAC; TJAM IAC e súmulas (2026-12-01).
- Pendências técnicas do brief 019: TJMT (GraphQL), TJPA (portal JS), TJBA IRDR/IAC (formulário), TJMA IRDR (texto fora do HTML), TJCE IRDR (imagem) (2026-12-01).
- Representativos de controvérsia da TRU6 e enunciados das Turmas Recursais da 6ª Região: fora do escopo do brief 018 (2026-12-01).
- Classificação (brief 031): parada por concordância abaixo de 80% na amostra (2026-12-01).
- Exportação (brief 029): feita, ignorando versões com REVISAO_HUMANA; parada sobre o legal_case_type de CONTROVERSIA, PUIL e SIRDR do STJ (2026-12-01).
- Súmulas do STM: conferir as 18 com o Pangea/BNP (2026-12-01).
- Súmulas do TSE: cobertas pelo Pangea/BNP até haver fonte oficial permitida (2026-11-30).
- Escolha definitiva entre os dois `Temas.csv` do STJ: hoje usa o mais recente; confirmar com `--inspecionar` (2026-11-29).

## 8. O que adotou das referências comuns

| Referência | Adotou? | Como ou por que não |
|---|---|---|
| Princípios e texto integral | sim | `AGENTS`, seções 3 e 4 |
| Documentos canônicos com nome do projeto | sim | `AGENTS_`, `CONTEXT_`, `ESTADO_ATUAL_` e `CLAUDE.md` de uma linha |
| Documentos commitados | sim | conflito com o `AGENTS_TEMPLATE` levado ao mantenedor |
| Código copiado do `jurimetria_comum` | sim | brief 002 |
| `porteiro` | sim | briefs de classificação |
