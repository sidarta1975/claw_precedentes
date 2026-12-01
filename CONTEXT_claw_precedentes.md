# CONTEXT — claw_precedentes

Histórico resumido do desenvolvimento. Só recebe acréscimos: entrada antiga não se reescreve, se corrige com entrada nova.

## Frentes

| Frente | Assunto | Situação |
|---|---|---|
| Única | Coletor nacional de precedentes | ativa |

## Frente única

| Data | Brief ou evento | O que entregou ou o que aconteceu | Decisão relevante | Commit |
|---|---|---|---|---|
| 2026-11-28 | Evento: criação do projeto | Plano versão 4 (`docs/plano_claw_precedentes_v4_2026-11-28.md`), avaliado em duas rodadas por cinco IAs e adequado aos padrões de `referencias`, `porteiro_local`, `jurimetria_comum` e `pandora_96` | Banco próprio e independente, no padrão de dados e de classificação do `pandora_96`; escala de hierarquia e lista de vinculantes do dono | — |
| 2026-11-28 | Evento: ajustes do plano 4.1 | Tamanho de contexto do modelo fixado e registrado; nota de incerteza sobre a força da decisão que nega a relevância do recurso especial | Entram nos briefs de classificação e no anexo B | — |
| 2026-11-28 | Evento: briefs 001 a 006 escritos | Esqueleto, código copiado do `jurimetria_comum`, vocabulários, banco, identificador estável e primeira fatia (temas do STJ) | Formato do identificador: `TRIBUNAL:ESPECIE[:ORGAO]:NUMERO` | — |
| 2026-11-29 | Brief 001 | Esqueleto: `pyproject.toml`, `verificar.sh`, `scripts/fechar_tarefa.sh`, configuração TOML, log, CLI `versao`, testes de guarda | Python 3.12 via `uv`; gate = ruff + mypy estrito + pytest | — |
| 2026-11-29 | Brief 002 | Cópia de `texto` 0.2 e `llm` 0.1 do `jurimetria_comum` (commit 8821d62) em `comum/` | `extracao.py` não copiado: depende de módulos fora do escopo | — |
| 2026-11-29 | Brief 003 | Vocabulários do `pandora_96` (commit 910b69b2) e tabelas de conversão de espécie e situação | TNU, TRU, TJM, `tese`, `enunciado` e `precedent_status` já existem no pandora: todos marcados disponíveis | — |
| 2026-11-29 | Brief 004 | Banco SQLite com nove tabelas, migrações e conexão que recusa UPDATE, DELETE, DROP e ALTER | Proibido `INSERT OR REPLACE` no código de gravação (o SQLite não avisa esse apagamento) | — |
| 2026-11-29 | Brief 005 | Identificador estável e `docs/contrato_identificador_v1.md` | Órgão em segmento próprio: `TST:OJ:SDI1:1` (o plano mostrava `TST:OJ_SDI1:1`); só existe uma grafia válida de cada identificador | — |
| 2026-11-29 | Brief 006 | Cliente HTTP educado, captura dos bytes, padronização igual à do pandora, registro de versões e eventos, coleta dos temas do STJ, CLI `coletar` | Recurso padrão: o `Temas.csv` mais recente; `--inspecionar` compara os dois; identificador repetido no mesmo arquivo vira evento `DUPLICIDADE` | — |
| 2026-11-30 | Evento: fechamento pelo Claude Code | `AGENTS` seções 2 e 8: o Claude Code roda `verificar.sh` e `fechar_tarefa.sh`; hook `.claude/hooks/bloquear_git_direto.sh` bloqueia commit, push, merge, reset e rebase fora do script; `fechar_tarefa.sh --inicial` para o primeiro commit | Commit só pelo script, agora rodado pelo Claude Code | — |
| 2026-11-30 | Brief 007 escrito | Súmulas do STJ pela página oficial (scon.stj.jus.br), primeira fonte em HTML | Dados abertos do STJ não têm súmulas; desaparecimento e mudança de página passam para brief posterior | — |
| 2026-11-30 | Brief 007 encerrado na fase 1 | `scon.stj.jus.br` responde com desafio do Cloudflare; cliente HTTP passa a tratar o desafio como `AcessoBloqueado` (8266ae8, a1c3375) | STJ/SUMULA = `SEM_COLETA_AUTOMATICA`; não se contorna bloqueio | 8266ae8 |
| 2026-11-30 | Brief 008 escrito | Súmulas do STJ pelo PDF oficial `VerbetesSTJ.pdf`, que responde sem desafio anti-robô | Dono revoga, para esta fonte, a vedação do brief 007 ao PDF; extração fixa `pdf_pypdf_v1`; se o PDF ganhar desafio, para | — |
| 2026-11-30 | Brief 009 escrito | STF: súmulas vinculantes, súmulas e temas de repercussão geral, um módulo por tipo | Regra de acesso consolidada: robots, desafio anti-robô = bloqueio, documento oficial sem desafio pode ser usado, preferência estruturado → página → PDF | — |
| 2026-11-30 | Brief 008 | Súmulas do STJ pelo PDF oficial: 676 súmulas (641 em vigor, 29 canceladas, 5 alteradas, 1 revogada), 0 saltos | Extração `pdf_pypdf_v1` com `pypdf` 7.2.0 fixo; corte só nas pontas; rodapé removido | 2baa831 |
| 2026-11-30 | Brief 009 | STF: 63 súmulas vinculantes, 736 súmulas e 1.292 teses de repercussão geral (819 com, 473 sem); 163 temas sem tese como salto | Marca de situação no fim do enunciado sai do texto e vai para `marca_no_texto`; "sem repercussão geral" = vigente; regra de acesso consolidada no `AGENTS`; cookies descartados a cada acesso | 8eb8d18 |
| 2026-11-30 | Briefs 010, 011 e 012 escritos | TST (súmulas, OJs por órgão, PNs, IRR), TSE (súmulas) e STM (súmulas e repetitivos), nesta ordem | Órgãos das OJs do TST fixos: SDI1, SDI1T, SDI2, SDC, PLENO; súmulas de TST, TSE e STM, PN, IAC e IRDR do TST sem nível na escala do pandora_96 | — |
| 2026-11-30 | Brief 010 | TST pelo Livro RTF oficial: 463 súmulas, 709 OJs, 120 PNs (1.225 textos conferidos com textutil); repetitivos bloqueados pelo portal após 37 pedidos | Redirecionamento passa a respeitar o robots.txt de cada salto; robots.txt bloqueado = domínio proibido; extração `rtf_v1`; situação por prefixo | a28d0c8 |
| 2026-11-30 | Brief 011 encerrado na fase 1 | `www.tse.jus.br/robots.txt` responde 403 (Akamai); página e PDF de súmulas não pedidos; um pedido com identificador curto registrado como desvio | TSE/SUMULA = `SEM_COLETA_AUTOMATICA`; releitura única do robots.txt junto com a nova tentativa dos repetitivos do TST | — |
| 2026-12-01 | Brief 012 | STM pela página oficial de súmulas: 18 súmulas (6 canceladas), sem saltos; 18 textos conferidos com extração independente; `jurisprudencia.stm.jus.br` proíbe tudo no robots.txt | Verbete como publicado, aspas incluídas, sem "Texto anterior:" e sem parêntese de publicação final; STM/SUMULA = `CERTIFICADO_COM_RESSALVAS`; STM/TEMA_REPETITIVO não encontrado em fonte permitida | — |
| 2026-12-01 | Evento: roteiro de tribunais | `docs/roteiro_tribunais_2026-12-01.md`: ordem das ondas por alcance da jurisprudência e volume (TNU e TJSP primeiro) | Ordem de coleta da etapa 4 em diante | — |
| 2026-12-01 | Decisão do dono sobre o roteiro | Roteiro aceito. FONAJE, FONAJEF e Jornadas do CJF saem das ondas: não são jurisprudência e só serão coletados depois de definida a classificação | Ondas renumeradas de 0 a 9 | — |
| 2026-12-01 | Evento: modo automático e briefs de todas as etapas | `AGENTS` seções 2 e 7 (modo automático, paradas obrigatórias, fila); padrão de coleta por tribunal; briefs 013 a 033 e `docs/fila_briefs.md` | Dono decide só as paradas; `ENUNCIADO` por órgão aguarda decisão do dono | — |
| 2026-12-01 | Brief 013 | TNU pelo CJF: 89 súmulas (lista e página de cada uma, textos idênticos) e 402 temas representativos (382 com tese); questões de ordem paradas (padrão item 3) | Nota de julgamento do fim do verbete vai para campos; tema da TNU = `tese` sem nível; coletas reais só em sequência (uma falhou por banco bloqueado) | código no commit do 014 |
| 2026-12-01 | Brief 014 | TJSP: 165 súmulas (PDF), 64 IRDR e 6 IAC (NUGEPNAC); cliente HTTP passa a tirar o BOM do robots.txt; regra de rótulo da tese corrigida após a 1ª coleta (16 versões corrigidas) | Situação pelo último parêntese em maiúsculas do título; sem marca = admitido (`afetado`); SUMULA/TJ sem nível | — |
| 2026-12-01 | Brief 015 | TRF4: 136 súmulas, 38 IRDR e 13 IAC pelas páginas oficiais; TRF3 sem resposta (tempo esgotado); TRF1 com robots.txt que proíbe todos os robôs fora dos buscadores | TRF3 e TRF1 = `SEM_COLETA_AUTOMATICA`; SUMULA/TRF com motivo do padrão (sem nível) | — |
| 2026-12-01 | Brief 016 (parcial) | TRT4: 142 súmulas e 9 teses prevalecentes; TRT1 robots 403; TRT2 parado (página irregular) e IRDR/IAC em Power BI; IRDR/IAC de TRT no precedentesWeb (JSF com sessão) não coletados; pje.trt15 robots 403 | Código do tribunal TRT04 (court_name); último parêntese vale; SUMULA e TESE de TRT sem nível | — |
| 2026-12-01 | Brief 016 (TRT15, TRT3) | TRT15: 146 súmulas pelo PDF compilado mais recente (rótulos lidos em sequência, número de página retirado); TRT3 e teses do TRT15 parados (estrutura varia por item / teses só em PDFs de RA) | Último parêntese do fim = publicação (regra do STM) | — |
| 2026-12-01 | Brief 017 | TJMG: 93 súmulas (PDF de nov/2026); TJRS: 38 IRDR e 6 IAC; TJRJ com certificado TLS não verificável; súmulas do TJRS em /static/ (robots); RUPE do TJMG é JSF; TJPR IRDR parado | Verificação TLS nunca desligada; verbete do TJMG termina em 'Órgão Julgador' | — |
