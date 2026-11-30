-- Classificação de uma versão (IA ou regra), no estilo do jurimetria_comum.
CREATE TABLE classificacao (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  external_id TEXT NOT NULL,           -- enunciado classificado
  versao_id INTEGER NOT NULL,          -- versao_enunciado classificada
  campos_json TEXT NOT NULL,           -- campos do pandora_96 preenchidos, em JSON
  trechos_json TEXT NOT NULL           -- trechos literais que justificam, em JSON
);
CREATE INDEX classificacao_chave ON classificacao(external_id, criado_em);
