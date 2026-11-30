-- Cada exportação entregue a um projeto consumidor.
CREATE TABLE entrega (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  consumidor TEXT NOT NULL,            -- projeto que recebe (ex.: pandora_96)
  contrato_versao TEXT NOT NULL,       -- versão do contrato de exportação
  conteudo_json TEXT NOT NULL,         -- resumo do que foi entregue, em JSON
  caminho_saida TEXT NOT NULL          -- caminho relativo do arquivo gerado
);
