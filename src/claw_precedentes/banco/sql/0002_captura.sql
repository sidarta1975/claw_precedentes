-- Cada arquivo bruto baixado, guardado em dados/capturas.
CREATE TABLE captura (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  fonte_id TEXT NOT NULL,              -- fonte de onde veio
  url TEXT NOT NULL,                   -- endereço baixado
  http_status INTEGER,                 -- código HTTP da resposta
  tipo_conteudo TEXT,                  -- Content-Type da resposta
  sha256_bytes TEXT NOT NULL,          -- hash dos bytes brutos (sha256:<hex>)
  tamanho_bytes INTEGER NOT NULL,      -- tamanho em bytes
  caminho_arquivo TEXT NOT NULL,       -- caminho relativo a pasta_dados
  execucao_id TEXT NOT NULL            -- execução que baixou
);
CREATE INDEX captura_sha256 ON captura(sha256_bytes);
