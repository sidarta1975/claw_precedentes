# Execução do brief 002 — Código copiado do jurimetria_comum

**Data:** 2026-11-28 · **Origem:** `jurimetria_comum`, commit `8821d62`

## Arquivos criados

- `src/claw_precedentes/comum/__init__.py`
- `src/claw_precedentes/comum/texto/`: `__init__.py`, `normalizacao.py`, `shingles.py`, `minhash.py`, `lsh.py` (versão 0.2)
- `src/claw_precedentes/comum/llm/`: `__init__.py`, `provedor.py`, `json_reparo.py`, `falso.py` (versão 0.1)
- `src/claw_precedentes/comum/VERSOES_COPIADAS.toml`
- `tests/comum/`: `__init__.py`, `conftest.py`, `texto/` (testes de normalização, MinHash e LSH copiados da origem), `llm/` (testes de provedor e reparo de JSON copiados da origem)
- `tests/fixtures/texto/modelos_sinteticos.json` (fixture sintética da origem)

Alterado: `pyproject.toml`, para isentar da regra de 100 colunas só a pasta `comum/`, porque o cabeçalho de cópia oficial é mais longo.

## Desvio do brief

`llm/extracao.py` **não** foi copiado. Ele depende de `esquemas/validador`, `texto/corte` e `texto/trecho`, fora do que o brief permitia. Entra no brief de classificação, com essas dependências. Registrado em `VERSOES_COPIADAS.toml`.

## Gate

```
Success: no issues found in 27 source files
48 passed
GATE VERDE
```

## Pendências

- Atualizar o `mapa_modulo_projeto.md` do `jurimetria_comum` com a coluna `claw_precedentes` (sessão daquele projeto).
- Fechamento:

```
scripts/fechar_tarefa.sh 002 pyproject.toml src/claw_precedentes/comum tests/comum tests/fixtures/texto
```
