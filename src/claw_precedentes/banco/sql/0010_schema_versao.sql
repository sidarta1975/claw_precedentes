-- Migrações aplicadas.
CREATE TABLE schema_versao (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da aplicação, ISO 8601 UTC
  numero INTEGER NOT NULL UNIQUE,      -- número da migração
  arquivo TEXT NOT NULL                -- nome do arquivo .sql
);
