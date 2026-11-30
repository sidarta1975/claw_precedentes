-- Manifesto de eventos de enunciados e fontes.
CREATE TABLE evento (
  id INTEGER PRIMARY KEY,              -- identificador interno da linha
  criado_em TEXT NOT NULL,             -- momento da gravação, ISO 8601 UTC
  modelo TEXT,                         -- modelo de IA usado, quando houver
  prompt_versao TEXT,                  -- versão do prompt usado, quando houver
  ferramenta TEXT,                     -- programa ou regra que gerou a linha
  confianca REAL CHECK (confianca IS NULL OR (confianca >= 0 AND confianca <= 1)), -- confiança 0 a 1
  versao_comum TEXT,                   -- versão do código copiado do jurimetria_comum
  external_id TEXT,                    -- enunciado; nulo para evento de fonte
  fonte_id TEXT,                       -- fonte relacionada
  tipo_evento TEXT NOT NULL CHECK (tipo_evento IN (
    'COLETA', 'NOVA_VERSAO_TEXTO', 'MUDANCA_SITUACAO', 'MUDANCA_PAGINA',
    'DESAPARECIMENTO', 'REAPARECIMENTO', 'SUSPENSAO', 'MODULACAO', 'DUPLICIDADE',
    'DIVERGENCIA', 'LIGACAO', 'CLASSIFICACAO', 'REVISAO_HUMANA', 'QUEBRA_COLETA')), -- tipo do evento
  dados_json TEXT NOT NULL,            -- detalhes do evento, em JSON
  captura_id INTEGER,                  -- captura que originou, quando houver
  execucao_id TEXT                     -- execução que gravou
);
CREATE INDEX evento_chave ON evento(external_id, criado_em);
