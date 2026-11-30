-- Fonte de coleta: página, API ou arquivo de dados abertos.
CREATE TABLE fonte (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  fonte_id TEXT NOT NULL,              -- nome estável da fonte (ex.: stj-precedentes-qualificados)
  court_name TEXT NOT NULL,            -- tribunal, no vocabulário court_name do pandora_96
  descricao TEXT NOT NULL,             -- descrição curta da fonte
  solucao_tecnica TEXT NOT NULL,       -- solução de coleta usada (API, CSV, HTML, PDF)
  enderecos_json TEXT NOT NULL,        -- endereços usados, em JSON
  regras_acesso_json TEXT NOT NULL,    -- robots.txt, intervalos e limites, em JSON
  verificado_em TEXT,                  -- última verificação manual da fonte, ISO 8601 UTC
  frequencia_json TEXT,                -- frequência de coleta, em JSON
  nivel_certificacao_json TEXT         -- nível de confiança na fonte, em JSON
);
CREATE INDEX fonte_chave ON fonte(fonte_id, criado_em);
