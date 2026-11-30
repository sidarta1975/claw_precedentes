# Coletor nacional de precedentes (`claw_precedentes`)

**Plano para deliberação do Comitê de Tecnologia**

| Item | Informação |
|---|---|
| Projeto | `claw_precedentes`, coletor nacional de precedentes |
| Pasta | `~/github/claw_precedentes` (a criar) |
| Data e versão | 28/11/2026, versão 4 |
| Substitui | Versão 3 (28/11/2026). Mudanças: segunda rodada de avaliação por cinco IAs, conferência no código do `pandora_96` e adoção do padrão de dados e de classificação do `pandora_96` (anexo E) |
| Situação | Aguardando deliberação |

---

## 1. O que se pede ao comitê

Aprovar cinco pontos:

1. **Criar um projeto novo**, separado do `claw_stj`, que continua como está.
2. **Usar IA local (offline)** para analisar sites e classificar os dados coletados, sob uma regra fixa: a IA nunca escreve nem altera texto jurídico.
3. **Ler páginas públicas dos tribunais de forma automatizada**, dentro da política de acesso responsável (seção 12).
4. **Pedir ao CNJ a credencial** de acesso oficial ao Banco Nacional de Precedentes (Pangea/BNP).
5. **Executar nas etapas da seção 9**, com relatório ao comitê ao fim de cada uma.

## 2. Resumo

O sistema reúne num banco próprio, com atualização periódica, as súmulas, teses e orientações de todos os tribunais brasileiros, de observância obrigatória ou persuasivas. Mantém uma memória de cada site de tribunal, registra tudo o que muda e classifica o que coleta.

O banco é **independente de qualquer consumidor**, mas **fala a língua da família de projetos**. Usa o padrão de dados e de classificação do `pandora_96`: os mesmos nomes de campo, a mesma escala de hierarquia, as mesmas listas de tribunais, situações e domínios jurídicos. Cada consumidor recebe uma exportação com contrato versionado. O `pandora_96` é o primeiro.

A divisão de trabalho é clara:

- **O coletor** busca, guarda, acompanha mudanças, certifica e classifica.
- **Os consumidores** usam os dados: o `pandora_96` divide em parágrafos, gera vetores, responde perguntas e gera peças; os projetos de jurimetria fazem análises.

## 3. Situação atual e lacuna

- O `claw_stj` coleta íntegras e espelhos de acórdãos do STJ e alimenta o `pandora_96`. Não cobre súmulas nem precedentes dos demais tribunais e não acompanha mudanças em sites.
- O `pandora_96` tem cerca de 1,18 milhão de jurisprudências, quase todas do STJ. A hierarquia de precedente só existe nos 2.896 documentos carregados da planilha do dono. Os conversores do `pandora_96` (módulo M00) tratam arquivos de alguns tribunais, mas a carga é manual e não há acompanhamento de mudanças.
- Falta uma fonte única, periódica e com histórico, que alimente todos os projetos.

## 4. Escopo

| Entra | Não entra |
|---|---|
| Precedentes de observância obrigatória (CPC, art. 927): controle concentrado, súmulas vinculantes, repercussão geral, recursos repetitivos, acórdãos em recurso especial sob o regime da relevância (art. 927, III-A, incluído pela Lei 15.484/2026, em vigor desde 3/9/2026), IRDR, IAC, súmulas do STF e do STJ, orientações de plenário e de órgão especial | Íntegras de decisões comuns (no caso do STJ, seguem no `claw_stj`) |
| Precedentes persuasivos: súmulas dos demais tribunais, orientações jurisprudenciais, enunciados de turmas de uniformização | Processos em segredo de justiça |
| Situação de cada enunciado ao longo do tempo, incluindo suspensão e modulação | Escrita, resumo ou alteração de texto jurídico por IA |
| Ligações entre enunciados declaradas pela fonte: cancela, revisa, supera, converte | Parágrafos, vetores, busca, respostas com citação, jurimetria: papel dos consumidores |
| Notícias, boletins e revistas como sinal: título, data e link | Texto integral de notícias e de publicações de terceiros |
| | Banco geral de processos do CNJ (Datajud) |

## 5. Fontes e hierarquia

| Fonte | Papel | Acesso |
|---|---|---|
| **Página oficial do enunciado no site do tribunal** | Fonte de maior confiabilidade. Prevalece em divergência | Leitura de páginas públicas (seção 12) |
| **Dados abertos do próprio tribunal** (STJ: "Precedentes qualificados", CSV; STF: Corte Aberta, CSV) | Forma preferencial de coletar o conteúdo do tribunal | Download direto |
| **Pangea/BNP, do CNJ** | Solução inicial para todos os tribunais e, depois, uma das fontes de conferência | Canal oficial com credencial de leitura. Até ela chegar, só teste de viabilidade pela consulta pública |
| **Notícias, boletins e revistas** | Sinal de novidade: o sistema vai buscar o enunciado na página oficial | Só título, data e link |

**Regra de divergência.** "Site do tribunal" significa a página oficial do enunciado, nunca notícia. Se texto ou situação divergirem entre o Pangea/BNP e essa página, vale a página. A divergência vira evento, com as duas versões guardadas.

## 6. Como funciona

Seis módulos independentes, cada um com entrada e saída definidas. O sistema funciona completo com a IA desligada: só a classificação fica pendente.

```
Coleta → Extração → Padronização → Registro → Classificação (IA) → Exportação
```

| Módulo | Faz | Não faz |
|---|---|---|
| **Coleta** | Baixa o original (HTML, PDF, CSV, JSON) e guarda o arquivo com sua impressão digital | Não interpreta conteúdo |
| **Extração** | Tira do original o texto e os campos do enunciado, por regras declaradas por site | Não altera o original |
| **Padronização** | Gera a versão padronizada do texto para comparação, no método do `pandora_96`: remoção de BOM, Unicode NFC, quebras de linha unificadas, espaços nas pontas removidos | Não substitui o texto extraído |
| **Registro** | Grava fichas e eventos, só por acréscimo; detecta mudança comparando impressões digitais | Não apaga nem sobrescreve |
| **Classificação** | Preenche tipo de ato, hierarquia, situação e domínios jurídicos (seção 11) | Não escreve texto |
| **Exportação** | Gera, a partir do banco, o formato de cada consumidor (seção 14) | Não guarda estado além do registro de entregas |

**Natureza da mudança.** Uma regra fixa separa três casos: mudança no texto do enunciado, mudança de situação e mudança só de página (layout, menu, data de acesso). Só as duas primeiras viram evento jurídico. A terceira vai para o registro técnico do site.

**Coletores reaproveitáveis.** Um coletor por solução técnica, não por tribunal.

**Execução.** Um comando roda os módulos em sequência, um de cada vez, e é chamado pelo agendador do macOS. Outro comando mostra a situação: última execução por fonte, nível de certificação e quebras de coleta. Rodar em sequência elimina gravação simultânea no banco sem precisar de fila.

## 7. Padrão de dados

### 7.1 Princípio

Todo campo que existe no `pandora_96` tem, no coletor, **o mesmo nome e o mesmo vocabulário**. Só os campos sem equivalente lá (procedência da coleta, certificação, eventos) são próprios do coletor. Assim, a exportação para o `pandora_96` é quase uma cópia, e qualquer outro consumidor recebe um vocabulário que já circula na família.

### 7.2 Campos do enunciado

| Campo | Origem do padrão | Como o coletor preenche |
|---|---|---|
| `court_name` | `pandora_96` (lista ampliada com TNU, TRU 1 a 6, TJMMG, TJMRS e TJMSP pelo brief 080) | Da fonte |
| `legal_case_type` | `pandora_96` (com `tese` e `enunciado` pelo brief 086) | Tabela fixa por espécie da fonte |
| `precedent_hierarchy` | Escala de 37 níveis do dono | Tabela fixa por espécie e tribunal; nunca por inferência do texto |
| `is_qualified_precedent` | Lista de níveis vinculantes do dono | Derivado da lista; nulo enquanto ela estiver vazia, como no `pandora_96` |
| `precedent_status`, `precedent_status_date`, `precedent_status_source` | `pandora_96` (brief 082) | A situação literal da fonte vai em `precedent_status_source`; a conversão para a lista (vigente, afetado, suspenso, alterado, revisado, cancelado, superado) é feita por tabela fixa |
| `external_id`, `external_source` | `pandora_96` (brief 081) | Identificador estável (seção 7.3) e `claw_precedentes` |
| `related_documents` | `pandora_96` (formato do brief 085) | Versão anterior e ligações declaradas pela fonte |
| `document_title` | `pandora_96` | Montado sem IA: espécie, número e tribunal (por exemplo "Súmula 479 do STJ") |
| `binding_thesis_text`, `case_summary` | `pandora_96` | Tese e ementa, como no conversor do STJ |
| `judging_body`, `judgment_date`, `publication_date`, `cnj_number`, `case_number` | `pandora_96` | Da fonte, quando houver; o processo paradigma vai em `cnj_number` |
| `legal_category_1`, `legal_category_2`, `legal_category_3`, `keywords`, `tags` | `pandora_96` (lista do pack, método do M02.4) | Classificação por IA (seção 11) |
| `source_url` | `pandora_96` | Endereço da página oficial |
| `source_metadata` | `pandora_96` (campo de procedência, brief 084) | Procedência do coletor: nível de certificação, versão do contrato, captura de origem |

**Como os tipos se combinam.** O par tipo de ato + hierarquia expressa quase todas as espécies sem vocabulário novo:

| Espécie | `legal_case_type` | `precedent_hierarchy` |
|---|---|---|
| Súmula vinculante | `sumula` | `2_Sumula_Vinculante_STF` |
| Tema de repercussão geral | `tese` | `3_Repercussao_Geral_STF` |
| Tema repetitivo do STJ | `recurso_repetitivo` | `4_Recurso_Repetitivo_STJ` |
| IRDR de TJ | `irdr` | `5_IRDR_TJ` |
| IAC de TRF | `tese` | `5_IAC_TRF` |
| Súmula do STJ | `sumula` | `6_Sumula_Persuasiva_STJ` |
| ADI | `acordao` | `1_ADI_STF` |
| Súmula da TNU | `sumula` | `9_Sumula_TNU` |

As lacunas da escala estão no anexo B. Até o dono decidir, esses enunciados saem sem nível e com a perda registrada.

### 7.3 Identificador estável

Formato: **tribunal + espécie + órgão (quando houver numeração própria) + número**.

| Caso | Exemplo |
|---|---|
| Súmula | `STJ:SUMULA:479` |
| Tema de repercussão geral | `STF:TEMA_RG:1234` |
| Controle concentrado | `STF:ADI:1234` e `STF:ADPF:1234` (espécie distingue) |
| Orientação com numeração por órgão | `TST:OJ_SDI1:1` e `TST:OJ_SDI2:1` |
| Uniformização | `TRU4:SUMULA:12` (o tribunal já distingue) |
| Enunciado sem número | tribunal + espécie + órgão + data de publicação + 8 primeiros caracteres da impressão digital da primeira redação |

O formato fica congelado no contrato de dados antes da Etapa 2.

### 7.4 Versão de texto e versão de situação

São duas dimensões separadas:

- **Versão de texto:** cada redação, identificada pela impressão digital do texto padronizado.
- **Situação:** muda por evento, sem texto novo.

A exportação leva um **manifesto de eventos**, de modo que o consumidor saiba de um cancelamento mesmo sem TXT novo. No `pandora_96`, isso usa a atualização do documento existente prevista no brief 083.

### 7.5 Suspensão e modulação

Entram como eventos com campos próprios:

- **suspensão:** abrangência (nacional, regional, só no tribunal), data de início, data de levantamento;
- **modulação:** marco temporal e texto literal da fonte.

## 8. O banco de dados

### 8.1 Princípios

- **Um lugar só para cada informação.** O texto fica em arquivo TXT. Fichas, eventos e classificações ficam no SQLite. Exportações são geradas do banco e podem ser refeitas.
- **Só de acréscimo**, no padrão do DDL do `jurimetria_comum`: sem `UPDATE`, sem gatilhos. Versão nova é linha nova. Toda tabela leva `criado_em`, `modelo`, `prompt_versao`, `ferramenta`, `confianca` e `versao_comum`.
- **Vocabulário em arquivo, não em código.** As listas vêm do pack do `pandora_96`, copiadas com versão e data. As tabelas de conversão (espécie para tipo e hierarquia, situação literal para lista) ficam em arquivos próprios, agrupadas por família de fraseado.

### 8.2 Tabelas

| Tabela | Conteúdo |
|---|---|
| `fonte` | Ficha de cada site ou fonte: endereços, solução técnica, regras de acesso, data da verificação, frequência por endereço, nível de certificação por tipo |
| `captura` | Cada original baixado: endereço, data, código de resposta, impressão digital dos bytes, caminho do arquivo |
| `enunciado` | Identificador estável, tribunal, espécie, órgão, número |
| `versao_enunciado` | Cada redação: caminho do TXT, impressão digital do texto padronizado, captura de origem |
| `evento` | Tudo o que acontece com um enunciado: coleta, mudança de texto, mudança de situação, suspensão, modulação, duplicidade, divergência, ligação, classificação, revisão humana |
| `classificacao` | Cada classificação da IA: campos, trecho que a justifica, modelo, versão do prompt, confiança |
| `execucao_evento` | Ciclo de cada execução, por acréscimo: início, ponto de retomada, fim, contagens, erro |
| `entrega` | Cada exportação: consumidor, versão do contrato, eventos e versões incluídos |
| `salto_numeracao` | Números sem enunciado com explicação (nunca usado, cancelado antes de publicar etc.), por tribunal e espécie |

As tabelas `tese_vinculante` e `status_vigencia` do `jurimetria_comum` não ficam no núcleo: são **exportação** para os projetos de jurimetria (seção 14).

## 9. Etapas

Sequenciais, sem prazos fixados. O que se aprova é a sequência e o critério de conclusão.

### Etapa 1. Base comum

- os seis módulos, com um site de teste;
- o banco (seção 8) e os vocabulários copiados do pack do `pandora_96`;
- as tabelas de conversão;
- os contratos de dados da exportação canônica (versão 1.0) e da exportação para o `pandora_96`;
- o comando de execução e o comando de situação;
- cópia periódica do banco, dos originais e dos TXT, juntos, fora do disco interno, com teste de restauração.

**Concluída quando:**

1. o site de teste percorre todo o caminho, da coleta à exportação, sem perda nem alteração de texto;
2. a restauração da cópia reproduz banco e arquivos;
3. as perdas de vocabulário estão marcadas na exportação. Perda conhecida e marcada não bloqueia a etapa.

### Etapa 2. Pangea/BNP para todos os tribunais

1. Enviar ao CNJ, num só e-mail, o pedido de credencial de **leitura** do canal oficial e o pedido de confirmação de que a consulta pública pode ser usada para o teste.
2. Enquanto a credencial não chega, fazer um **teste de viabilidade** pela consulta pública, em ritmo baixo, respeitando o `robots.txt` e **com os precedentes cancelados incluídos**.
3. O Pangea/BNP é considerado **razoável** se cumprir os cinco requisitos:
   1. permite listar tudo, por tribunal e por tipo;
   2. traz o texto do enunciado ou da tese;
   3. traz situação e datas;
   4. cobre todos os tribunais, ou informa quais não enviaram dados;
   5. responde de forma estável em consultas repetidas.
4. Se aprovado, a carga completa é feita pelo canal oficial, quando a credencial chegar. Se a credencial for negada, a decisão sobre usar a consulta pública volta ao comitê com o resultado do teste.
5. Se falhar nos requisitos 1 ou 2, esta etapa sai do plano e o trabalho começa pela etapa 3.

**Concluída quando** todos os enunciados disponíveis estão no banco, com origem registrada, e uma segunda carga não duplica nada.

### Etapa 3. Tribunais superiores

STF, STJ, TST, TSE e STM, pela etapa-padrão (seção 10). Antes da leitura de páginas, entram as fontes estruturadas: Corte Aberta do STF e "Precedentes qualificados" do STJ.

**Concluída quando** os cinco tribunais estão certificados para todos os tipos de enunciado que publicam.

### Etapa 4. Pesquisa dos demais sites

Levantamento dos demais tribunais, incluindo a TNU e a conferência das exportações que o CJF oferece para ela. Sites com características técnicas parecidas são agrupados, e a ordem segue três critérios:

| Critério | O que mede |
|---|---|
| **Simplicidade** | Quanto o site aproveita de soluções prontas, e se oferece fonte estruturada |
| **Segurança** | Se o site permite coleta automática e se a estrutura é estável |
| **Importância** | Porte do tribunal na classificação do CNJ e quantidade de precedentes |

O ramo da Justiça não é critério. Primeiro vêm os sites que aceitam solução pronta.

**Concluída quando** cada site tem ficha completa, grupo técnico e posição na ordem.

### Etapa 5. Ondas de sites

Os grupos são trabalhados na ordem da etapa 4, cada site pela etapa-padrão.

**Concluída** a cada onda, quando todos os sites dela têm nível de certificação. O site que proibir coleta automática fica como `SEM_COLETA_AUTOMATICA` e segue coberto pelo Pangea/BNP.

### Etapa 6. Sinais de terceiros

Revistas e portais especializados, só como sinal de descoberta.

**Concluída quando** as fontes escolhidas geram sinais e cada sinal leva a uma consulta à página oficial.

## 10. Etapa-padrão de cada site

1. **Reconhecimento.** A página passa por uma limpeza determinística (scripts, estilos, menus e atributos visuais removidos) antes de chegar à IA. A IA propõe **configuração** (endereços e seletores), nunca código, e só endereços dentro do domínio do tribunal. Primeiro se pergunta se uma solução pronta serve. Nada vale antes de passar no teste.
2. **Coleta**, pela melhor fonte do tribunal: dados abertos ou exportação; se não houver, leitura de página. Sites já mapeados rodam só por regras, sem IA.
3. **Memória e mudanças.** Originais guardados, texto padronizado comparado, mudança classificada pela natureza.
4. **Certificação**, com cinco testes:
   1. nada falta em relação ao Pangea/BNP e à listagem do próprio site;
   2. a numeração não tem saltos sem explicação na tabela `salto_numeracao`;
   3. uma segunda execução não duplica nada;
   4. uma mudança, simulada ou real, é detectada e registrada;
   5. uma amostra de textos coincide exatamente com a fonte.
5. **Classificação** (seção 11), só depois da certificação.

**Níveis de certificação**, por tribunal e por tipo de enunciado:

| Nível | Critério |
|---|---|
| `CERTIFICADO` | Os cinco testes passam, com conferência pelo Pangea/BNP e pela listagem do site |
| `CERTIFICADO_COM_RESSALVAS` | Os cinco testes passam, mas a conferência usa só a listagem do site e a numeração (Pangea/BNP indisponível ou sem aquele tribunal) |
| `PARCIAL` | Algum teste falha, ou parte do acervo não é acessível (por exemplo, PDF escaneado sem OCR) |
| `SEM_COLETA_AUTOMATICA` | O site proíbe coleta automática ou não é tecnicamente acessível |

Se o site mudar de layout e a coleta quebrar, o sistema registra a quebra, mostra no comando de situação, suspende a coleta daquele site e volta ao passo 1.

## 11. Classificação

### 11.1 Quem preenche o quê

| Campo | Quem preenche | Por quê |
|---|---|---|
| `legal_case_type` | Tabela fixa por espécie da fonte | A fonte diz a espécie; não há o que interpretar |
| `precedent_hierarchy` | Tabela fixa por espécie e tribunal | É o primeiro nível de prioridade do próprio `pandora_96`: a fonte |
| `is_qualified_precedent` | Lista de níveis vinculantes do dono | Decisão do dono, separada da escala |
| Situação literal | IA extrai da página o trecho da situação, sem reescrever | Cada tribunal escreve de um jeito |
| `precedent_status` | Tabela fixa converte a situação literal | Conversão auditável |
| `legal_category_1`, `legal_category_2`, `legal_category_3`, `keywords`, `tags` | IA, com a lista do pack e o método em duas fases do M02.4 do `pandora_96` | Mesmo enunciado com o mesmo domínio nos dois bancos |
| Duplicidade duvidosa | IA confirma ou descarta (seção 11.3) | Só os casos que a regra não resolve |

### 11.2 Como a IA roda nesta máquina

- **Máquina:** MacBook Pro M5 Pro, 48 GB de memória unificada, macOS.
- **Ollama compartilhado.** Antes de cada lote, uma consulta ao `porteiro`, nunca por item, conforme `porteiro_local/docs/INTEGRACAO.md`:

  | Código | Significa | O que o coletor faz |
  |---|---|---|
  | 0 | Cabe | Roda |
  | 1 | Não cabe sem tirar outro modelo da memória | Consulta de novo a cada minuto por até 15 minutos; depois roda e registra "rodou com memória cheia segundo o porteiro" |
  | 2 | O Ollama da porta não respondeu | Registra e segue o comportamento de Ollama fora do ar; nunca inicia nem reinicia o Ollama |
  | 3 | Erro de uso ou falha do porteiro | Segue como se o porteiro não existisse e registra aviso |

- **Porta 11435**, o servidor fixo mantido pelo LaunchAgent `com.ollama.cervello`, sempre ligado, porque os lotes são agendados e não podem depender do Ollama.app aberto.
- **Modelo único:** o mesmo que o M02.4 do `pandora_96` usa para classificar, hoje `qwen2.5:7b`, para que a classificação coincida nos dois bancos. Se a comparação de modelos do `pandora_96` (brief 079) trocar o modelo, o coletor acompanha por brief. Temperatura 0.
- **Interface de chamada:** a `ProvedorLLM` do `jurimetria_comum`, com reparo de JSON e provedor falso para testes.

### 11.3 Duplicidade

Em três passos, nesta ordem:

1. **Pela identidade:** mesmo tribunal e mesmo número de tema, súmula ou processo paradigma confirmam duplicidade sem comparar texto.
2. **Pelo texto, sem modelo:** comparação exata do texto padronizado e, para quase-iguais, MinHash com agrupamento LSH, do subpacote `texto` do `jurimetria_comum`, implementados só com biblioteca padrão. Tamanho dos fragmentos, número de permutações e faixa de dúvida ficam em configuração e são registrados a cada execução. São calibrados com súmulas curtas e com textos que só diferem em números.
3. **Pela IA:** só os pares na faixa de dúvida, com justificativa registrada.

### 11.4 Texto inteiro

Todo texto é tratado por inteiro, pela regra geral de `referencias`. A limpeza do passo 1 da seção 10 remove só o que não é conteúdo. Texto que não cabe no contexto é processado em partes que cobrem tudo. Se as partes concordarem, vale o resultado; se discordarem, o caso vai para revisão humana.

### 11.5 Controles

- Vocabulário fechado, copiado do pack do `pandora_96`.
- Cada resposta da IA vem em campos fixos, com o trecho que a justifica, e é validada antes de entrar.
- Revisão humana quando a confiança é baixa, quando falta trecho de justificativa, quando os campos se contradizem, quando a classificação muda em relação à anterior ou quando as partes de um texto longo discordam.
- **Conjunto de referência**: 200 enunciados conferidos por advogado, estratificados por tipo e domínio, com casos de duplicidade, cancelamento e divergência. É criado antes de a classificação entrar em produção e serve também ao `pandora_96`, que hoje não tem gabarito de acerto. O modelo precisa atingir um mínimo nele; se não atingir, a troca volta ao dono com os números, por brief.
- Reclassificação nunca apaga a anterior.

## 12. Política de acesso responsável

- Preferir sempre a fonte estruturada oficial à leitura de página.
- Ler e obedecer ao `robots.txt` (o arquivo em que o site declara o que robôs podem acessar) e aos termos de uso, registrando a data da verificação. Onde houver proibição, não coletar por robô.
- Identificar o robô com o nome do projeto e um contato.
- Ritmo baixo: 2 a 5 segundos entre acessos, uma conexão por site, nova tentativa com espera crescente em erro.
- Nunca contornar senha, captcha ou bloqueio.
- Baixar só o que mudou e manter cópia local.

## 13. Regras que nunca mudam

1. O texto guardado é idêntico ao publicado pela fonte.
2. A IA nunca escreve nem altera texto jurídico.
3. Em operação, nenhum dado sai do computador.
4. Todo item tem origem rastreável: endereço, data e impressão digital do original e do texto.
5. O banco é só de acréscimo: nada é apagado nem sobrescrito.
6. Executar duas vezes não duplica dados.
7. A falha em um site não interrompe os demais.
8. As regras de acesso de cada site são respeitadas.
9. Em divergência entre fontes, prevalece a página oficial do enunciado.
10. Todo texto é tratado por inteiro.
11. O banco não depende de nenhum consumidor; consumidor novo ganha exportação nova.
12. Hierarquia e tipo de ato vêm da fonte por tabela fixa, nunca por inferência do texto.

Cada regra vira um teste automatizado.

## 14. Entrega aos consumidores

### 14.1 Princípio

O banco é a fonte de verdade. Cada consumidor recebe uma **exportação** com **contrato de dados versionado**. Mudança no contrato gera versão nova; a anterior continua disponível até o consumidor migrar. A exportação é **incremental**: entrega o que é novo, revisado, cancelado ou divergente desde a última entrega registrada em `entrega`, com o manifesto de eventos. Leitura direta do SQLite fica fora do contrato: quem lê direto assume o risco de mudanças de estrutura.

### 14.2 Formatos

| Consumidor | Formato |
|---|---|
| **Qualquer projeto** | JSON Lines com os campos da seção 7.2 e o manifesto de eventos |
| **Projetos de jurimetria** (lex_hub, sergio, trf6, pandora_96) | Tabelas `tese_vinculante` e `status_vigencia` no padrão do DDL do `jurimetria_comum`, com `classe_precedente` convertida da hierarquia por tabela |
| **`pandora_96`** | Um TXT por versão de enunciado, com cabeçalho YAML, na pasta de entrada `raw/legal_case` (anexo A) |

### 14.3 Ordem de execução com o `pandora_96`

A exportação real para o `pandora_96` só começa depois dos briefs dele que criam os tribunais (080), o identificador externo (081), a situação (082), a atualização sem documento novo (083), o campo de procedência (084) e os tipos `tese` e `enunciado` (086). Antes disso, o coletor guarda os dados e não exporta, para não criar documento duplicado nem ter documento recusado na entrada.

### 14.4 Convivência com o que já está no `pandora_96`

Decisões propostas, a confirmar pelo dono (anexo B):

1. **Um preenchimento único do identificador externo** nos 2.896 documentos da planilha do dono (repercussão geral e repetitivos), pelo fluxo de briefs do `pandora_96`, antes da primeira exportação. Sem isso, a exportação do coletor criaria cópias desses temas.
2. **Os conversores do M00 continuam para as planilhas do dono**, e as fontes oficiais passam a vir do coletor. Um mesmo enunciado não entra pelos dois caminhos.

## 15. Padrões da máquina adotados

| Padrão | Origem | Como entra no projeto |
|---|---|---|
| Princípios: modularidade, simplicidade e qualidade | `referencias/LEIA-ME.md` | Critério de todas as decisões |
| Dados tratados por inteiro | `referencias/LEIA-ME.md` | Regra 10 e seção 11.4 |
| Documentos canônicos com nome do projeto | `referencias/LEIA-ME.md` | `AGENTS_claw_precedentes.md`, `CONTEXT_claw_precedentes.md`, `ESTADO_ATUAL_claw_precedentes.md` e `CLAUDE.md` de uma linha |
| Documentos do desenvolvimento commitados, em commit separado do código | `referencias/LEIA-ME.md` (07/11/2026) | Adotado. O conflito com o `AGENTS_TEMPLATE` e com o `CLAUDE.md` do `pandora_96` vai ao mantenedor de `referencias`, como manda a seção 6 do `LEIA-ME` |
| Código só muda por brief | `referencias/LEIA-ME.md` | Briefs `docs/briefs/brief_claw_precedentes_NNN_<assunto>_<data>.md`; correção urgente é um brief curto |
| Comandos e prompts cada um num bloco próprio | `referencias/LEIA-ME.md` | Em todos os documentos |
| Pilha: Python 3.11 a 3.13, `uv`, `ruff`, `mypy` estrito, `pytest`, gate `verificar.sh` com `GATE VERDE`; configuração em TOML | `porteiro_local` e `jurimetria_comum` | Igual |
| Código comum copiado, nunca importado, com cabeçalho de origem e versão | `jurimetria_comum` | Cópias de `texto`, `llm`, `esquemas/vocabularios` e `ddl`, com a versão copiada registrada; quando a `VERSAO` de origem mudar, a atualização vem por brief |
| Padrão de dados e de classificação | `pandora_96` (pack `packs/sample`) | Seções 7 e 11; vocabulários copiados com versão e data |
| Banco só de acréscimo, com colunas de rastreio | `jurimetria_comum/ddl/README_ddl.md` | Seção 8 |
| Consulta ao `porteiro` antes de lote no Ollama | `porteiro_local/docs/INTEGRACAO.md` | Seção 11.2 |
| Nenhum dado real, caminho absoluto ou segredo no repositório | `jurimetria_comum/AGENTS.md` | Teste de guarda no gate |

## 16. Infraestrutura

- **Onde roda:** MacBook Pro M5 Pro, 48 GB, macOS.
- **Banco:** SQLite em disco local. Originais e TXT em pastas próprias, fora do banco e do git.
- **Agendamento:** LaunchAgent do macOS, chamando o Python pelo caminho completo, como exige o `porteiro`.
- **Cópia:** banco, originais e TXT juntos, fora do disco interno, com teste de restauração. O destino é definido pelo dono.
- **Software:** Python e bibliotecas de código aberto. Leitor de páginas e leitor de PDF entram por brief. OCR só por brief, se uma fonte exigir.

## 17. Riscos e respostas

| Risco | Resposta |
|---|---|
| Pangea/BNP não é razoável ou a credencial é negada | A etapa 2 sai; a conferência passa a ser pela listagem e pela numeração, com nível `CERTIFICADO_COM_RESSALVAS` |
| Pangea/BNP incompleto mascara falhas de coleta | Conferência também pela listagem do site e pela numeração |
| Tribunal proíbe robôs | `SEM_COLETA_AUTOMATICA`, coberto pelo Pangea/BNP |
| Site muda de layout | Quebra registrada, coleta do site suspensa, novo mapa e nova certificação |
| Classificação errada | Revisão humana nos casos da seção 11.5; hierarquia e tipo não dependem da IA |
| Classificação diferente da do `pandora_96` | Mesma lista, mesmo método e mesmo modelo |
| Duplicação no `pandora_96` | Exportação só depois dos briefs 080 a 086 e do preenchimento do identificador externo nos documentos antigos |
| Memória cheia no Ollama | Regra do `porteiro` (seção 11.2) |
| Consumidor muda de padrão | Exportação nova; o banco não muda |
| Dependência de uma única pessoa | Documentos canônicos, testes, gate e etapa-padrão repetível |

## 18. Como medir o resultado

| Indicador | Como se mede |
|---|---|
| Cobertura | Níveis de certificação por tribunal e por tipo |
| Completude | Enunciados coletados sobre identificados na fonte, descontados os saltos explicados |
| Atualidade | Tempo entre a publicação e o registro do evento, comparado à frequência definida |
| Fidelidade | Coincidência exata com a fonte em auditoria por amostra |
| Qualidade da classificação | Acertos no conjunto de referência e confirmações na revisão humana |
| Confiabilidade | Execuções concluídas sem intervenção, pelo registro de execuções |

As metas numéricas serão fixadas ao fim da etapa 3.

## 19. Alternativas avaliadas

- **Ampliar o `claw_stj`.** Descartada: quebraria duas regras centrais dele.
- **Um projeto por tribunal.** Descartada: o reaproveitamento por solução técnica evita repetir lógica.
- **Usar o banco do `pandora_96` como banco do coletor.** Descartada: amarraria o coletor a um consumidor. O coletor adota o **padrão** do `pandora_96`, não o banco nem a esteira.
- **Copiar a esteira de processamento do `pandora_96`** (resumo, parágrafos, vetores, respostas). Descartada: é uso dos dados, papel de cada consumidor.
- **Vocabulário e tabela de força próprios.** Descartada: a escala e a lista de vinculantes do dono já existem e valem para a família.
- **Depender só do Pangea/BNP.** Descartada: a página oficial é mais confiável.
- **PostgreSQL, armazenamento de objetos, WARC, fila, painéis.** Descartadas por simplicidade.
- **Modelo de embeddings para duplicidade.** Descartada: identidade e MinHash resolvem sem modelo.
- **IA em nuvem.** Descartada: o requisito é funcionar offline.

## 20. Deliberação

| Ponto | Aprovado | Aprovado com ressalvas | Não aprovado | Observações |
|---|---|---|---|---|
| 1. Projeto novo, separado do `claw_stj` | ☐ | ☐ | ☐ | |
| 2. IA local para analisar sites e classificar dados, sem escrever nem alterar texto jurídico | ☐ | ☐ | ☐ | |
| 3. Leitura automatizada de páginas públicas, conforme a seção 12 | ☐ | ☐ | ☐ | |
| 4. Pedido de credencial ao CNJ | ☐ | ☐ | ☐ | |
| 5. Execução nas etapas da seção 9, com relatório ao fim de cada uma | ☐ | ☐ | ☐ | |

---

## Anexo A. Exportação para o `pandora_96`

Um TXT por versão de enunciado, na pasta `raw/legal_case`, lido pelo módulo de entrada (`module_01_ingestion`). Comportamentos do `pandora_96` conferidos no código em 28/11/2026:

- campo fora do esquema e sem coluna é descartado com aviso;
- valor fora de vocabulário fechado faz o documento inteiro ser recusado;
- `document_category` e `validation` no cabeçalho são ignorados: a categoria vem da pasta e `sourced` é automático;
- jurisprudência exige `court_name`, `legal_case_type` e `document_title`.

**Cabeçalho gerado:** todos os campos da seção 7.2 que tiverem valor, só com valores das listas fechadas do `pandora_96`. Não vão no cabeçalho `document_category`, `validation` e `document_id`.

**Corpo:** ementa e tese, nessa ordem e com rótulo, quando a fonte tem as duas, como no M00; senão, o texto do enunciado. O TXT original do coletor continua intacto.

**Perdas:** enunciado sem nível na escala sai sem `precedent_hierarchy`, e a perda vai em `source_metadata`. Enunciado de tribunal fora da lista não é exportado e fica registrado em `entrega` até a lista mudar.

## Anexo B. Decisões pendentes do dono

| Decisão | Proposta deste plano |
|---|---|
| Nível da escala para acórdão em recurso especial sob relevância (art. 927, III-A) | Criar nível 4, ao lado dos repetitivos do STJ |
| Nível para súmula do TST | Criar no nível 6, ao lado da OJ do TST |
| Nível para súmula de TRF (já pendente no `pandora_96`) | Criar no nível 6 ou 8, a critério do dono |
| Lista de níveis vinculantes | Os níveis do art. 927, I a V, conforme o relatório de sugestões ao `pandora_96` |
| Preenchimento do identificador externo nos 2.896 documentos da planilha | Fazer uma vez, antes da primeira exportação |
| Conversores do M00 | Manter para as planilhas do dono; fontes oficiais pelo coletor |
| Destino da cópia de segurança | Disco externo ou outro volume, a critério do dono |
| Conflito sobre commitar documentos | Levar ao mantenedor de `referencias` |

## Anexo C. Glossário mínimo

- **Enunciado.** Texto de uma súmula, tese ou orientação. Unidade de registro.
- **Identificador estável.** Tribunal + espécie + órgão + número; não muda quando o texto muda.
- **Versão de texto.** Cada redação, identificada pela impressão digital do texto padronizado.
- **Evento.** Registro datado de algo que aconteceu com um enunciado.
- **Manifesto de eventos.** Lista dos eventos entregues a um consumidor, para que ele saiba de mudanças sem texto novo.
- **Certificação.** Testes que confirmam que a coleta está completa, sem duplicação e fiel à fonte.
- **Hierarquia do dono.** Escala de 37 níveis de `precedent_hierarchy`, ordenada pelo art. 927.
- **Contrato de dados.** Arquivo que define o que cada consumidor recebe, com versão.
- **Porteiro.** Programa da máquina que informa se um modelo cabe na memória do Ollama.
- **MinHash.** Técnica de comparação de textos quase iguais, sem modelo de IA.

## Anexo D. Referências

1. Lei 15.484/2026 (art. 927, III-A, do CPC).
2. Resolução CNJ 444/2022 e Portaria CNJ 116/2022 (Banco Nacional de Precedentes).
3. Documentação técnica do Pangea/BNP: https://docs.pdpj.jus.br/servicos-negociais/pangeabnp/
4. STJ, Portal de Dados Abertos: https://dadosabertos.web.stj.jus.br/dataset/
5. STF, Corte Aberta.
6. `~/github/referencias`: `LEIA-ME.md`, `metodologia/`, `llm_offline_por_projeto.md`.
7. `~/github/porteiro_local`: `docs/INTEGRACAO.md`.
8. `~/github/jurimetria_comum`: `README.md`, `ddl/README_ddl.md`, `esquemas/vocabularios/`, `texto/`, `llm/`.
9. `~/github/pandora_96`: `packs/sample/schemas/metadados_all.csv`, `packs/sample/config/`, `pandora/modules/module_01_ingestion/`, `pandora/database/repositories/document.py`, descrição do processamento de jurisprudência de 28/11/2026 e briefs 079 a 086.

## Anexo E. Registro das sugestões avaliadas

Para não reabrir as mesmas discussões nas próximas versões.

**Primeira rodada (versão 2 → 3):** aceitas 17, em parte 6, demais recusadas. Destaques aceitos: recurso especial sob relevância; identificador estável; original, texto extraído e texto padronizado separados; módulos independentes; contrato de dados; certificação em níveis; notícias como sinal. Recusados: PostgreSQL, WARC, prazos, consultoria jurídica, onda por ramo da Justiça, camada de busca no coletor.

**Segunda rodada (versão 3 → 4):**

| Sugestão | Decisão | Motivo |
|---|---|---|
| Identificador sem colisão (controle concentrado, órgão, sem número) | Aceita | Base de todo o histórico |
| Versão de texto separada de versão de situação, com manifesto | Aceita | Cancelamento sem mudança de texto |
| Suspensão e modulação como eventos estruturados | Aceita | Filtro pelos consumidores |
| Execução e exportação só por acréscimo | Aceita | Coerência com a regra 5 |
| Identidade antes do MinHash; parâmetros em configuração | Aceita | Exatidão e simplicidade |
| Regra de consolidação de partes | Aceita | Regra do texto inteiro |
| IA extrai situação literal; tabela converte | Aceita | Contradição da versão 3 |
| Saltos de numeração explicados como dado | Aceita | Evita falsos `PARCIAL` |
| Critérios objetivos dos níveis | Aceita | Níveis só tinham nome |
| Tabelas do `jurimetria_comum` como exportação | Aceita | Regra 11 |
| Leitura direta do SQLite fora do contrato | Aceita | Sentido do contrato |
| Conjunto de referência antes da produção | Aceita | Mede o modelo antes de usá-lo |
| Contratos definidos na Etapa 1 | Aceita | — |
| Comando de execução e comando de situação | Aceita | Orquestração e acompanhamento simples |
| Códigos do `porteiro` explicados no plano | Aceita | Leitura autossuficiente |
| Cópia com originais e TXT, fora do disco interno | Aceita | Regra 5 |
| Sincronia do código copiado | Em parte | Registro de versão e brief; sem teste automático de comparação |
| Alerta | Em parte | Registro e comando de situação; sem e-mail |
| OCR | Em parte | `PARCIAL` até haver brief |
| TNU/CJF | Em parte | Conferido na etapa 4 |
| Abortar lote no código 1 do `porteiro` | Recusada | Contraria a regra deliberada do `porteiro` |
| Correção urgente sem brief | Recusada | Código só muda por brief; brief curto resolve |
| Especificidade sobre data no conflito de documentos | Recusada | O `LEIA-ME` vale para todos; conflito vai ao mantenedor |
| Metas, esforço, papéis, prazos, corte por retorno | Recusadas | Prazo e velocidade fora desta etapa |
| Parecer jurídico, privacidade das capturas, transparência | Recusadas | Segurança fora desta etapa |
| DJEN como sensor; painel de observabilidade | Recusadas | Ruído; comando de situação basta |
| Modelo com cinco entidades | Recusada | Enunciado com campos de ligação basta |

**Adoção do padrão do `pandora_96` (após a segunda rodada):**

| Decisão | Motivo |
|---|---|
| Escala de hierarquia do dono no lugar da tabela de força própria | Uma classificação só, decisão do dono de 24/11 |
| Lista de vinculantes do dono no lugar do alcance próprio | Idem |
| Rótulo "Persuasiva" mantido nos níveis de súmula | Decisão do dono; efeito vinculante pela lista |
| Par tipo de ato + hierarquia no lugar de vocabulário próprio de tipos | Expressa quase tudo sem campos novos |
| Nomes e listas dos campos iguais aos do `pandora_96` | Mesma língua na família |
| Classificação de domínios com a lista e o método do M02.4 | Mesmo resultado nos dois bancos |
| Modelo único igual ao do M02.4 (hoje `qwen2.5:7b`) | Coincidência da classificação; menos memória ocupada |
| Esteira de processamento do `pandora_96` não copiada | Modularidade |
