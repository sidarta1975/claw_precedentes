-- Súmula, tema, tese ou orientação, pelo identificador estável.
CREATE TABLE enunciado (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  external_id TEXT NOT NULL,           -- identificador estável TRIBUNAL:ESPECIE[:ORGAO]:NUMERO
  court_name TEXT NOT NULL,            -- tribunal, no vocabulário court_name
  especie TEXT NOT NULL,               -- espécie, no vocabulário especie
  orgao TEXT,                          -- órgão, só para espécies numeradas por órgão
  numero TEXT                          -- número normalizado; nulo quando não há número
);
CREATE UNIQUE INDEX enunciado_external_id ON enunciado(external_id);
