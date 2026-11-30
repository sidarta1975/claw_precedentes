-- Números que faltam numa sequência, com explicação.
CREATE TABLE salto_numeracao (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  court_name TEXT NOT NULL,            -- tribunal
  especie TEXT NOT NULL,               -- espécie
  orgao TEXT,                          -- órgão, quando a espécie numera por órgão
  numero TEXT NOT NULL,                -- número ausente
  explicacao TEXT NOT NULL             -- por que falta (cancelado, nunca publicado...)
);
