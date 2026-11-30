-- Diário de execuções: início, pontos de retomada, fim ou erro.
CREATE TABLE execucao_evento (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  execucao_id TEXT NOT NULL,           -- identificador da execução
  fase TEXT NOT NULL CHECK (fase IN ('INICIADA', 'PONTO', 'CONCLUIDA', 'ERRO')), -- fase
  modulo TEXT NOT NULL,                -- módulo (coleta, extracao, padronizacao...)
  fonte_id TEXT,                       -- fonte tratada, quando houver
  contagens_json TEXT NOT NULL,        -- contagens até aqui, em JSON
  ponto_retomada TEXT,                 -- onde retomar se parar
  erro TEXT                            -- mensagem de erro, na fase ERRO
);
CREATE INDEX execucao_evento_chave ON execucao_evento(execucao_id, criado_em);
