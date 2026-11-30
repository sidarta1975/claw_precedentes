-- Versão do texto: nova linha só quando o hash do texto padronizado muda.
CREATE TABLE versao_enunciado (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  external_id TEXT NOT NULL,           -- enunciado a que pertence
  captura_id INTEGER NOT NULL,         -- captura de onde o texto saiu
  sha256_texto TEXT NOT NULL,          -- hash do texto padronizado (sha256:<hex>)
  texto_tipo TEXT NOT NULL CHECK (texto_tipo IN ('TESE', 'QUESTAO', 'ENUNCIADO', 'EMENTA')), -- tipo do texto
  caminho_txt TEXT NOT NULL,           -- caminho relativo do .txt
  campos_fonte_json TEXT NOT NULL      -- campos como vieram da fonte, em JSON
);
CREATE INDEX versao_enunciado_chave ON versao_enunciado(external_id, criado_em);
