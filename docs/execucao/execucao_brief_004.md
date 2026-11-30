# Execução do brief 004 — banco append-only e migrações

Data: 2026-11-29. Resultado: GATE VERDE (83 testes).

## O que foi feito

- `src/claw_precedentes/banco/sql/0001_fonte.sql` a `0009_salto_numeracao.sql`: as nove
  tabelas do brief, com as colunas comuns do jurimetria_comum (`id`, `criado_em`,
  `modelo`, `prompt_versao`, `ferramenta`, `confianca` com CHECK 0–1, `versao_comum`),
  cada coluna comentada, CHECK de `tipo_evento`, `fase` e `texto_tipo`, e os índices pedidos.
- `0010_schema_versao.sql`: número, arquivo e `criado_em`. É aplicada primeiro quando o
  banco é novo, porque as outras precisam dela para se registrar.
- `banco/conexao.py`: `abrir` (WAL, `foreign_keys=OFF`, `busy_timeout=5000`, recusa
  UPDATE, DELETE, DROP e ALTER em qualquer tabela), `abrir_para_migracao` (só leitura,
  CREATE TABLE/INDEX e registro em `schema_versao`), `mais_recente`, `agora_utc`.
- `banco/migracoes.py`: `aplicar` idempotente; `arquivos` recusa números repetidos.
- CLI: `iniciar-banco` cria `dados/claw_precedentes.db`.
- Testes em `tests/banco/` (bancos criados em pasta temporária).

## Limite conhecido

O SQLite não avisa o autorizador quando `INSERT OR REPLACE` apaga uma linha por conflito
de chave única. A regra do projeto passa a ser: **nunca usar `OR REPLACE`** no código
de gravação (brief 006 segue isso). Se um dia for preciso blindar também esse caso,
o caminho é trocar `UNIQUE` por verificação explícita antes do INSERT.

## Observação de ambiente

O banco real deve ficar no disco do Mac (`dados/`). Na máquina virtual usada nesta
execução, SQLite sobre a pasta montada falha; por isso os testes usam pasta temporária.
