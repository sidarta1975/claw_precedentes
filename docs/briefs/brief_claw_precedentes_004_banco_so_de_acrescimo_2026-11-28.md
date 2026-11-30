# Brief 004 — Banco só de acréscimo

**Projeto:** `claw_precedentes` · **Data:** 2026-11-28 · **Depende de:** brief 001

## Objetivo

Criar o banco SQLite do coletor, com as nove tabelas do plano, as migrações e uma conexão que **recusa** `UPDATE` e `DELETE` em qualquer tabela. A regra "nada é apagado nem sobrescrito" deixa de ser convenção e passa a ser imposta pelo próprio banco.

## Por que

O histórico permanente é a razão de ser do projeto. Se a regra dependesse só de disciplina, um único `UPDATE` descuidado apagaria a versão anterior de um enunciado sem deixar rastro.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seção 8
3. `~/github/jurimetria_comum/jurimetria_comum/ddl/README_ddl.md` e `ddl/001_achados_agente.sql`, como modelo do formato

## Escopo

Criar:

- `src/claw_precedentes/banco/__init__.py`
- `src/claw_precedentes/banco/conexao.py`
- `src/claw_precedentes/banco/migracoes.py`
- `src/claw_precedentes/banco/sql/0001_fonte.sql` a `0009_salto_numeracao.sql`
- `src/claw_precedentes/banco/sql/0010_schema_versao.sql`
- `tests/banco/test_conexao.py`
- `tests/banco/test_migracoes.py`

Alterar:

- `src/claw_precedentes/cli.py`, para acrescentar o subcomando `iniciar-banco`.

## Fora do escopo

Gravação de enunciados (brief 006), leitura de "mais recente por chave" além do mínimo para testes.

## Especificação

1. **Colunas comuns a todas as tabelas**, como no DDL do `jurimetria_comum`: `id INTEGER PRIMARY KEY`, `criado_em TEXT NOT NULL` (ISO 8601 UTC), `modelo TEXT`, `prompt_versao TEXT`, `ferramenta TEXT`, `confianca REAL` (com `CHECK` entre 0 e 1), `versao_comum TEXT`. Cada coluna tem comentário no fim da linha dizendo o que guarda.
2. **Tabelas e colunas próprias:**

   | Tabela | Colunas |
   |---|---|
   | `fonte` | `fonte_id`, `court_name`, `descricao`, `solucao_tecnica`, `enderecos_json`, `regras_acesso_json`, `verificado_em`, `frequencia_json`, `nivel_certificacao_json` |
   | `captura` | `fonte_id`, `url`, `http_status`, `tipo_conteudo`, `sha256_bytes`, `tamanho_bytes`, `caminho_arquivo`, `execucao_id` |
   | `enunciado` | `external_id` (único), `court_name`, `especie`, `orgao`, `numero` |
   | `versao_enunciado` | `external_id`, `captura_id`, `sha256_texto`, `texto_tipo`, `caminho_txt`, `campos_fonte_json` |
   | `evento` | `external_id` (nulo para evento de fonte), `fonte_id`, `tipo_evento`, `dados_json`, `captura_id`, `execucao_id` |
   | `classificacao` | `external_id`, `versao_id`, `campos_json`, `trechos_json` |
   | `execucao_evento` | `execucao_id`, `fase`, `modulo`, `fonte_id`, `contagens_json`, `ponto_retomada`, `erro` |
   | `entrega` | `consumidor`, `contrato_versao`, `conteudo_json`, `caminho_saida` |
   | `salto_numeracao` | `court_name`, `especie`, `orgao`, `numero`, `explicacao` |

3. **`CHECK` de valores** nas colunas de lista:
   - `tipo_evento`: `COLETA`, `NOVA_VERSAO_TEXTO`, `MUDANCA_SITUACAO`, `MUDANCA_PAGINA`, `DESAPARECIMENTO`, `REAPARECIMENTO`, `SUSPENSAO`, `MODULACAO`, `DUPLICIDADE`, `DIVERGENCIA`, `LIGACAO`, `CLASSIFICACAO`, `REVISAO_HUMANA`, `QUEBRA_COLETA`;
   - `fase`: `INICIADA`, `PONTO`, `CONCLUIDA`, `ERRO`;
   - `texto_tipo`: `TESE`, `QUESTAO`, `ENUNCIADO`, `EMENTA`.
4. **Índices:** `enunciado(external_id)` único; `versao_enunciado(external_id, criado_em)`; `evento(external_id, criado_em)`; `captura(sha256_bytes)`; `execucao_evento(execucao_id, criado_em)`.
5. **`conexao.py`:**
   - `abrir(caminho: Path) -> sqlite3.Connection` abre com `journal_mode=WAL`, `foreign_keys=OFF` (como no DDL comum) e `busy_timeout=5000`;
   - registra com `set_authorizer` uma função que nega `SQLITE_UPDATE` e `SQLITE_DELETE` em qualquer tabela e nega `DROP` fora das migrações;
   - `abrir_para_migracao(caminho)` é a única exceção e só permite `CREATE`.
6. **`migracoes.py`:** `aplicar(conexao) -> list[str]` aplica, em ordem, os arquivos `.sql` ainda não registrados em `schema_versao`, e é idempotente. `schema_versao` guarda número, nome do arquivo e `criado_em`.
7. **Leitura padrão:** a "versão vigente" de qualquer coisa é a linha mais recente por chave (`ORDER BY criado_em DESC, id DESC`). Função auxiliar `mais_recente(conexao, tabela, chave, valor)`.
8. **Subcomando:** `python -m claw_precedentes.cli iniciar-banco` cria `dados/claw_precedentes.db` e aplica as migrações.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Teste: um `UPDATE` e um `DELETE` em qualquer tabela, pela conexão de `abrir`, levantam erro.
3. Teste: `aplicar` rodado duas vezes não muda nada na segunda.
4. Teste: um `tipo_evento` fora da lista é recusado pelo `CHECK`.
5. Teste: `mais_recente` devolve a linha de maior `criado_em`.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. Na fase 1, mostrar o SQL completo das nove tabelas para aprovação.

## Recomendação de execução

**Claude Opus 5.5.** O modelo de dados é a peça que mais gera retrabalho se nascer errada.
