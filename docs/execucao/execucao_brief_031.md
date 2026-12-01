# Execução do brief 031 — Classificação por IA offline

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** **parada específica do brief.** Na amostra de controle de 50 enunciados, a concordância do modelo ficou abaixo do mínimo de 80%:
- **`legal_category_2`:** **62%** (30 de 48 respondidas);
- **`legal_category_1`:** **54%** (26 de 48);
- **rejeitadas:** 2 respostas, por trecho que não estava literalmente no texto.

O acervo **não foi classificado**.

O código está pronto e testado (commit `8dc5ec3`, gate verde com 401 testes): o porteiro antes de cada lote, o provedor do Ollama, a validação contra o vocabulário e o trecho literal, a gravação em `classificacao` com evento `CLASSIFICACAO`, a amostra e o comando `classificar amostra | acervo`.

A duplicidade (item 5 do brief) **não foi implementada**. Ela depende da mesma IA na faixa de dúvida e fica para depois da decisão sobre a qualidade do modelo.

## Fase 1 — Proposta

| Peça | Conteúdo |
|---|---|
| `ia/porteiro.py` | `decidir(modelo, porta)` aplica a regra da integração: 0 roda; 1 espera 60 s por até 15 min e roda com o aviso "rodou com memória cheia segundo o porteiro"; 2 não roda; 3, JSON ilegível ou falha roda com aviso |
| `ia/ollama.py` | `ProvedorOllama` (interface `ProvedorLLM`): `localhost:11435/api/generate`, temperatura 0, `num_ctx` 8192 (o mesmo do `pandora_96`) e semente 0; `PromptCortado` quando `prompt_eval_count` chega a 98% do `num_ctx` |
| `classificacao.py` | prompt `cls_v1`; `validar` (vocabulário, 1 a 3 categorias, trecho literal, confiança de 0 a 1); `classificar` grava `classificacao` e `CLASSIFICACAO` (aceita ou rejeitada, com motivo); `alvos` (versão vigente, sem as marcadas como erro); `amostra` (reprodutível, pelo sha256 do identificador) |
| `cli.py` | `classificar amostra [--tamanho 50]` e `classificar acervo [--lote 200]`, com o porteiro antes de cada lote |

## Fase 2 — Crítica

- **Campos da IA.** A IA só preenche `legal_category_1` e `legal_category_2`. Tipo e hierarquia continuam na tabela fixa (regra 12). Ela nunca escreve texto jurídico: o trecho é conferido como cópia literal.
- **Rede.** Nenhum dado sai da máquina; o Ollama é local.
- **Porteiro.** Consultado em 2026-12-01 às 17h12, com `cabe qwen2.5:7b --porta 11435 --json`, e de novo pelo comando antes do lote. Os dois responderam 0 ("cabe"). A configuração do Ollama não foi mudada.

## Fase 4 — Testes

`tests/test_classificacao.py`, com 8 testes, todos com o provedor falso e um porteiro simulado:
- gravação válida;
- 5 tipos de rejeição;
- amostra reprodutível;
- regras do porteiro: 0, 2, 3 e 1 por 15 minutos.

## Fase 5 — Amostra de controle

- **Execução:** `classificar amostra` em 4 min 8 s, com 50 alvos, 48 aceitos e 2 rejeitados.
- **Gravação:** 48 linhas em `classificacao` e 50 eventos `CLASSIFICACAO`.
- **Relatório:** `dados/relatorios/classificacao_amostra_20261201-201843.json`.

**Regra do gabarito, escrita antes de olhar as respostas do modelo:**
1. `legal_category_2`: para cada enunciado, um conjunto de áreas aceitáveis, pelo assunto do verbete. A primeira é a principal.
2. Concorda quando a **primeira** área do modelo está no conjunto.
3. `legal_category_1`: tabela fixa a partir da área principal. `publico` para administrativo, tributário, constitucional, penal, processo penal, processo civil, processo trabalhista, previdenciário, eleitoral, militar, ambiental, urbanístico, financeiro, econômico, internacional público e direitos humanos; `privado` para as demais.

**Gabarito (áreas aceitáveis):**

| # | Áreas aceitáveis |
|---|---|
| 1 | tributario / previdenciario / constitucional |
| 2 | tributario / processo_civil |
| 3 | tributario / constitucional |
| 4 | trabalho |
| 5 | trabalho |
| 6 | processo_penal |
| 7 | administrativo |
| 8 | trabalho / sindical |
| 9 | sindical / processo_trabalhista / trabalho / processo_civil |
| 10 | processo_civil / tributario |
| 11 | constitucional / financeiro / bancario |
| 12 | trabalho |
| 13 | processo_trabalhista / trabalho |
| 14 | imobiliario / contratos / processo_civil |
| 15 | administrativo / civil_parte_geral / processo_civil |
| 16 | administrativo / previdenciario |
| 17 | trabalho |
| 18 | previdenciario / constitucional |
| 19 | tributario |
| 20 | constitucional / direitos_humanos |
| 21 | trabalho |
| 22 | administrativo / processo_civil / constitucional |
| 23 | imobiliario / contratos |
| 24 | trabalho / sindical |
| 25 | processo_civil / constitucional |
| 26 | administrativo |
| 27 | previdenciario / constitucional / pessoa_deficiencia / idoso |
| 28 | trabalho |
| 29 | trabalho / sindical |
| 30 | tributario |
| 31 | administrativo / constitucional / trabalho |
| 32 | constitucional / administrativo / previdenciario |
| 33 | processo_civil / previdenciario |
| 34 | tributario |
| 35 | processo_trabalhista / administrativo / processo_civil |
| 36 | processo_trabalhista / sindical / trabalho / administrativo |
| 37 | processo_trabalhista |
| 38 | tributario / previdenciario |
| 39 | trabalho / sindical |
| 40 | constitucional / administrativo |
| 41 | tributario |
| 42 | previdenciario |
| 43 | trabalho / previdenciario |
| 44 | processo_civil |
| 45 | tributario / administrativo / financeiro |
| 46 | processo_trabalhista |
| 47 | processo_civil / constitucional |
| 48 | trabalho |
| 49 | constitucional / processo_trabalhista / sindical / trabalho |
| 50 | processo_trabalhista / processo_civil |

**Discordâncias e rejeições** (modelo × gabarito):

    1 STF:TEMA_RG:723                  modelo privado/['previdenciario'] | gabarito publico/['tributario', 'previdenciario', 'constitucional']  CAT1
     2 STJ:TEMA_REPETITIVO:981          modelo privado/['obrigacoes', 'processo_civil'] | gabarito publico/['tributario', 'processo_civil'] CAT2 CAT1
     3 STF:TEMA_RG:1035                 modelo privado/['tributario'] | gabarito publico/['tributario', 'constitucional']  CAT1
     6 TJMG:SUMULA:73                   modelo privado/['obrigacoes', 'processo_civil'] | gabarito publico/['processo_penal'] CAT2 CAT1
     7 STJ:SUMULA:275                   modelo privado/['obrigacoes'] | gabarito publico/['administrativo'] CAT2 CAT1
    10 STJ:TEMA_REPETITIVO:239          modelo privado/['obrigacoes', 'processo_civil'] | gabarito publico/['processo_civil', 'tributario'] CAT2 CAT1
    11 STF:TEMA_RG:98                   modelo privado/['financeiro', 'obrigacoes'] | gabarito publico/['constitucional', 'financeiro', 'bancario']  CAT1
    13 TST:SUMULA:153                   modelo privado/['obrigacoes'] | gabarito publico/['processo_trabalhista', 'trabalho'] CAT2 CAT1
    14 STF:SUMULA:180                   modelo privado/['obrigacoes', 'contratos'] | gabarito privado/['imobiliario', 'contratos', 'processo_civil'] CAT2 
    15 STF:SUMULA:443                   modelo privado/['obrigacoes'] | gabarito publico/['administrativo', 'civil_parte_geral', 'processo_civil'] CAT2 CAT1
    16 TNU:TEMA_REPETITIVO:328          modelo privado/['trabalho', 'previdenciario'] | gabarito publico/['administrativo', 'previdenciario'] CAT2 CAT1
    18 STJ:CONTROVERSIA:426             modelo privado/['previdenciario'] | gabarito publico/['previdenciario', 'constitucional']  CAT1
    19 STJ:SUMULA:464                   modelo privado/['obrigacoes'] | gabarito publico/['tributario'] CAT2 CAT1
    20 STF:TEMA_RG:855                  modelo publico/['trabalho', 'constitucional'] | gabarito publico/['constitucional', 'direitos_humanos'] CAT2 
    26 TRU5:TESE:5181351520164058100    modelo publico/['trabalho', 'previdenciario'] | gabarito publico/['administrativo'] CAT2 
    31 TRT15:SUMULA:48                  REJEITADA | gabarito ['administrativo', 'constitucional', 'trabalho']
    33 TRU5:TESE:5010511220184058203    modelo privado/['previdenciario'] | gabarito publico/['processo_civil', 'previdenciario']  CAT1
    34 STJ:TEMA_REPETITIVO:1226         modelo privado/['trabalho', 'financeiro'] | gabarito publico/['tributario'] CAT2 CAT1
    35 TRT20:IRDR:11                    REJEITADA | gabarito ['processo_trabalhista', 'administrativo', 'processo_civil']
    36 TST:OJ:SDC:5                     modelo privado/['trabalho'] | gabarito publico/['processo_trabalhista', 'sindical', 'trabalho', 'administrativo']  CAT1
    37 TRT08:SUMULA:31                  modelo privado/['trabalho', 'obrigacoes'] | gabarito publico/['processo_trabalhista'] CAT2 CAT1
    38 STJ:TEMA_REPETITIVO:1174         modelo privado/['trabalho', 'obrigacoes'] | gabarito publico/['tributario', 'previdenciario'] CAT2 CAT1
    41 STF:TEMA_RG:630                  modelo privado/['tributario', 'obrigacoes'] | gabarito publico/['tributario']  CAT1
    42 STJ:TEMA_REPETITIVO:1117         modelo privado/['trabalho', 'obrigacoes'] | gabarito publico/['previdenciario'] CAT2 CAT1
    44 TRF4:IRDR:7                      modelo privado/['obrigacoes'] | gabarito publico/['processo_civil'] CAT2 CAT1
    46 TRT18:SUMULA:28                  modelo privado/['trabalho', 'processo_trabalhista'] | gabarito publico/['processo_trabalhista'] CAT2 CAT1
    50 TST:OJ:SDI1:286                  modelo privado/['obrigacoes'] | gabarito publico/['processo_trabalhista', 'processo_civil'] CAT2 CAT1

**Concordância:** respondidas 48/50; concordância cat2 30/48 = 62%; cat1 26/48 = 54%; sobre 50: cat2 60%, cat1 52%

**Padrões do erro:**
- **`obrigacoes`:** o modelo usa essa área para temas processuais, tributários e administrativos (itens 7, 10, 13, 15, 19, 44, 50).
- **Previdência e tributos:** ele confunde previdenciário e tributário com `trabalho` (itens 34, 38, 42).
- **`privado`:** quase sempre marca `privado`, mesmo para direito tributário e processual.
- **Rejeitadas (31, 35):** o trecho citado não estava no texto.

## Parada — concordância abaixo de 80% (parada específica do brief)

**Pergunta ao dono:** como seguir com a classificação?
- (a) Ajustar o prompt (`cls_v2`) e repetir a amostra, sem trocar de modelo. Por exemplo: dizer que processo é direito público, e que tributos e previdência têm área própria.
- (b) Comparar com outro modelo, pelo brief 079 do `pandora_96`, e acompanhar a escolha dele.
- (c) Esperar o conjunto de referência de 200 enunciados conferidos por advogado (plano, 11.5) antes de qualquer classificação.

## Decisões tomadas sem o dono

1. **`num_ctx` 8192 e semente 0**, iguais aos do `pandora_96` (`settings.yaml` lido, sem alteração).
2. **Gabarito do próprio relatório,** com a regra explícita acima, como o brief pede. O conjunto de referência do advogado (plano, 11.5) continua pendente.
3. **Duplicidade adiada.** Ela depende da IA na faixa de dúvida, que só faz sentido depois de aprovar a qualidade do modelo.
4. **As 48 classificações da amostra ficam no banco** (append-only), com `prompt_versao` `cls_v1`. Uma reclassificação futura não as apaga.
