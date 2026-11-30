# Execução do brief 001 — Esqueleto do projeto

**Data:** 2026-11-28 · **Executado por:** Claude (sessão do Claude App, no ambiente de trabalho do Mac, por ordem expressa do dono)

## Arquivos criados

- `pyproject.toml`, `uv.lock`, `.python-version` (3.12)
- `verificar.sh`, `scripts/fechar_tarefa.sh`
- `.gitignore`, `CLAUDE.md`
- `config/config_exemplo.toml`
- `src/claw_precedentes/__init__.py`, `config.py`, `registro_log.py`, `cli.py`
- `tests/__init__.py`, `tests/test_config.py`, `tests/test_cli.py`, `tests/test_guarda.py`
- `tests/fixtures/.gitkeep`, `docs/execucao/.gitkeep`

Os documentos (AGENTS, CONTEXT, ESTADO_ATUAL, plano e briefs) já estavam nos lugares do Escopo.

## Gate

```
All checks passed!
Success: no issues found in 8 source files
12 passed
GATE VERDE
```

## Aceite

1. Gate verde: sim.
2. `python -m claw_precedentes.cli versao` mostra `claw_precedentes 0.1.0` e a pasta de dados: sim.
3. Um `.db` fora de `dados/` reprova o `test_guarda`: sim, conferido e o arquivo de teste apagado.
4. Documentos nos lugares do Escopo: sim.

## Observações

- O ambiente de execução foi a máquina Linux de trabalho do Claude no Mac, com a pasta montada. Lá o SQLite do cache do `mypy` falha na pasta montada; o gate rodou com `MYPY_CACHE_DIR=/tmp/mypyc`. No Mac, `./verificar.sh` roda sem ajuste.
- O ambiente virtual ficou fora da pasta do projeto. No Mac, o primeiro `./verificar.sh` cria o `.venv` próprio.
- `git init` e remoto continuam com o dono.

## Pendências

- Criar o repositório git e rodar o fechamento:

```
git init
```

```
scripts/fechar_tarefa.sh 001 pyproject.toml uv.lock .python-version verificar.sh scripts/fechar_tarefa.sh .gitignore config/config_exemplo.toml src/claw_precedentes/__init__.py src/claw_precedentes/config.py src/claw_precedentes/registro_log.py src/claw_precedentes/cli.py tests/__init__.py tests/test_config.py tests/test_cli.py tests/test_guarda.py tests/fixtures/.gitkeep docs/execucao/.gitkeep
```
