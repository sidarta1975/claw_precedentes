# Brief 006 — Primeira fatia: precedentes qualificados do STJ

**Projeto:** `claw_precedentes` · **Data:** 2026-11-28 · **Depende de:** briefs 003, 004 e 005

## Objetivo

Coletar o conjunto "Precedentes qualificados" do portal de dados abertos do STJ e percorrer, pela primeira vez, todo o caminho do coletor:

1. baixar o original e guardá-lo com sua impressão digital;
2. extrair cada tema;
3. padronizar o texto no método do `pandora_96`;
4. gravar o TXT idêntico à fonte;
5. registrar enunciados, versões e eventos.

Uma segunda execução não duplica nada.

## Por que

É a menor fatia que mostra o coletor funcionando com dado real. A fonte é estruturada e oficial: não exige leitura de página nem IA, e cobre milhares de temas repetitivos, IACs e controvérsias do STJ. Tudo o que for construído aqui (coleta educada, captura, padronização, registro, idempotência) é reaproveitado pelos coletores seguintes.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seções 5, 6, 7, 8 e 12
3. `docs/contrato_identificador_v1.md`
4. `~/github/pandora_96/pandora/modules/module_01_ingestion/service.py`, funções `normalize_text` e `compute_main_text_hash` (só leitura, para reproduzir o método)

## A fonte, conferida em 28/11/2026

- **Página:** `https://dadosabertos.web.stj.jus.br/dataset/precedentes-qualificados`. Licença Creative Commons Atribuição.
- **Recursos (CSV):** `Temas.csv`, `Processos.csv`, `dicionario-temas.csv` e `dicionario-processos.csv`. Há **dois** recursos chamados `Temas.csv` e dois chamados `Processos.csv`, sem explicação da diferença na página.
- **API:** `GET https://dadosabertos.web.stj.jus.br/api/3/action/package_show?id=precedentes-qualificados` lista os recursos com `id`, `url` e `last_modified`.
- **Separador:** ponto e vírgula.
- **Campos de `Temas.csv`** (pelo dicionário): `sequencialPrecedente`, `tipoPrecedente` (controvérsia, tema repetitivo, IAC, SIRDR ou PUIL), `numeroPrecedente`, `dataPrimeiraAfetacao`, `dataJulgamento`, `situacao`, `informacoesComplementares`, `questaoSubmetidaAJulgamento`, `teseFirmada`, `anotacoesNUGEPNAC`, `delimitacaoJulgado`, `entendimentoAnterior`, `referenciaLegislativa`, `referenciaSumular`, `sumulaOriginada`, `audienciaPublica`, `dataAudienciaPublica`, `orgaoJulgador`, `Assuntos`, `numeroRepercussaoGeralSTF`, `descricaoRepercussaoGeral`.

## Escopo

Criar:

- `src/claw_precedentes/coleta/__init__.py`
- `src/claw_precedentes/coleta/http.py`
- `src/claw_precedentes/coleta/captura.py`
- `src/claw_precedentes/padronizacao.py`
- `src/claw_precedentes/registro.py`
- `src/claw_precedentes/execucao.py`
- `src/claw_precedentes/fontes/__init__.py`
- `src/claw_precedentes/fontes/stj_precedentes_qualificados.py`
- `tests/fixtures/stj_temas_amostra.csv` (sintético, 6 linhas, os cinco tipos e um tema sem tese)
- `tests/fixtures/stj_package_show_amostra.json` (sintético)
- `tests/coleta/test_http.py`
- `tests/coleta/test_captura.py`
- `tests/test_padronizacao.py`
- `tests/test_registro.py`
- `tests/fontes/test_stj_precedentes_qualificados.py`

Alterar:

- `src/claw_precedentes/cli.py`, para acrescentar o subcomando `coletar stj-precedentes-qualificados`;
- `src/claw_precedentes/vocabularios/conversao_situacao.json`, para acrescentar a família `STJ`.

## Fora do escopo

- `Processos.csv`: a ligação com processos paradigma vem em brief próprio.
- Interpretação de suspensão e de modulação em `informacoesComplementares`: exige IA e entra com a classificação.
- Detecção de desaparecimento e mudança de página (brief 007), exportação e certificação.

## Especificação

1. **`coleta/http.py`:** cliente `httpx` com:
   - identificação `claw_precedentes/<versão> (+<contato_robo>)`;
   - conferência do `robots.txt` do domínio com `urllib.robotparser` antes do primeiro acesso, guardada em memória durante a execução;
   - intervalo aleatório entre `intervalo_min_s` e `intervalo_max_s` entre acessos ao mesmo domínio;
   - uma conexão por domínio;
   - nova tentativa com espera crescente (1, 2 e 4 segundos) em erro 5xx ou de rede, respeitando `Retry-After`;
   - `robots.txt` que proíbe o endereço levanta `AcessoProibido`, e a fonte é registrada como pulada.
2. **`coleta/captura.py`:** `guardar(conexao, fonte_id, url, resposta) -> Captura`:
   - grava os bytes originais em `dados/capturas/<fonte_id>/<AAAAMMDD-HHMMSS>_<sha12>.<ext>`;
   - se já existe captura com o mesmo SHA-256, não grava o arquivo de novo, mas registra a linha;
   - registra em `captura` URL, código HTTP, tipo de conteúdo, tamanho e SHA-256 dos bytes.
3. **`padronizacao.py`:** `padronizar(texto) -> str` e `impressao(texto_padronizado) -> str`, reproduzindo exatamente `normalize_text` e `compute_main_text_hash` do `pandora_96`: remoção de BOM, NFC, quebras de linha unificadas, remoção de caracteres de controle exceto tabulação e quebra de linha, espaços nas pontas, e `sha256:<hex>`. Teste com os mesmos casos do `pandora_96`.
4. **Fonte STJ (`fontes/stj_precedentes_qualificados.py`):**
   1. Consulta o `package_show`. Na fase 1, baixar os dois `Temas.csv` e mostrar as diferenças (tamanho, `last_modified`, cabeçalho, contagem de linhas) para o dono decidir qual usar ou se usa os dois.
   2. Baixa o recurso escolhido pela captura. Detecta a codificação (UTF-8 primeiro; se falhar, a que a fase 1 identificar) e registra qual foi usada. Os bytes originais nunca são alterados.
   3. Lê com `csv` da biblioteca padrão, separador `;`. Linha que não abre registra evento `QUEBRA_COLETA` e segue para a próxima.
   4. **Espécie** por `tipoPrecedente`: tema repetitivo → `TEMA_REPETITIVO`; IAC → `IAC`; SIRDR → `SIRDR`; controvérsia → `CONTROVERSIA`; PUIL → `PUIL`. Valor desconhecido: evento `QUEBRA_COLETA`, linha pulada.
   5. **Identificador:** `identificador.formar("STJ", especie, numeroPrecedente)`.
   6. **Texto do enunciado:** `teseFirmada` quando preenchida (`texto_tipo = TESE`); senão `questaoSubmetidaAJulgamento` (`texto_tipo = QUESTAO`). O TXT é o valor do campo **exatamente como está** no CSV decodificado, sem nenhum corte ou ajuste. Caminho: `dados/textos/STJ/<especie>/<numero>/<sha12>.txt`.
   7. **Demais campos** da linha vão em `campos_fonte_json`, com os nomes e valores exatos do CSV.
5. **`registro.py`:** `registrar_versao(conexao, enunciado, texto, texto_tipo, campos, captura_id, execucao_id) -> ResultadoRegistro`:
   - enunciado novo: grava `enunciado`, `versao_enunciado` e evento `COLETA`;
   - enunciado existente com a mesma impressão do texto da versão mais recente: não grava nada;
   - impressão diferente: nova `versao_enunciado` e evento `NOVA_VERSAO_TEXTO`, com as impressões antiga e nova.

   **Situação:** o valor literal de `situacao` vai em `dados_json` do evento `COLETA`. Se o valor literal mudar em relação ao último registrado, entra um evento `MUDANCA_SITUACAO` com o literal antigo, o novo e a conversão pela tabela (ou nula, se não houver entrada).
6. **Conversão de situação do STJ:** na fase 1, listar os valores distintos de `situacao` na fonte real e propor a tabela para `conversao_situacao.json` (família `STJ`). Valor sem entrada não é erro: fica com conversão nula e aparece no relatório.
7. **`execucao.py`:** `iniciar(modulo, fonte_id) -> execucao_id`, `ponto(execucao_id, contagens, ponto_retomada)`, `concluir(...)` e `falhar(..., erro)`, todos gravando em `execucao_evento`. A retomada a partir do ponto fica para o brief 008; aqui só se grava.
8. **Subcomando:** `python -m claw_precedentes.cli coletar stj-precedentes-qualificados` roda tudo e, no fim, mostra as contagens (linhas lidas, enunciados novos, versões novas, mudanças de situação, linhas com erro) e o caminho do log.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, só com os arquivos de exemplo, sem rede.
2. Teste: a amostra sintética gera 6 enunciados, 6 versões e 6 eventos `COLETA`. Rodando de novo, não grava nenhuma linha.
3. Teste: alterar uma vírgula na tese da amostra gera uma versão nova e um evento `NOVA_VERSAO_TEXTO`. Alterar só `situacao` gera um evento `MUDANCA_SITUACAO` e nenhuma versão.
4. Teste: o TXT gravado é byte a byte igual ao campo da amostra.
5. Teste: `padronizar` e `impressao` dão o mesmo resultado que as funções do `pandora_96` para os casos de BOM, CRLF, caractere de controle e NFC.
6. **Execução real, só com ordem do dono na mensagem:** uma coleta real roda até o fim. O relatório de execução traz as contagens, os valores distintos de `situacao` e de `tipoPrecedente`, e as linhas com erro.
7. Uma segunda execução real não grava nenhum enunciado nem versão.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. A fase 1 inclui as consultas de leitura à fonte real (`package_show` e os dois `Temas.csv`), dentro das regras de acesso, para mostrar codificação, diferenças entre os recursos e valores distintos de `situacao` e `tipoPrecedente`.

## Recomendação de execução

**Claude Opus 5.5.** É a primeira fatia ponta a ponta, com dado real, e fixa os padrões que todos os coletores vão reaproveitar.
