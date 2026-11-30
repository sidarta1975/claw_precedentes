# Brief 001 — Esqueleto do projeto

**Projeto:** `claw_precedentes` · **Data:** 2026-11-28 · **Depende de:** nada

## Objetivo

Criar o projeto em `~/github/claw_precedentes`, com a pilha da casa, o gate, a configuração, o teste de guarda e um comando de linha de comando que roda e não faz nada além de mostrar a versão.

## Por que

Todos os briefs seguintes dependem desta base. Sem gate e sem teste de guarda desde o primeiro dia, dado real ou caminho de máquina entram no repositório sem ninguém perceber.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seções 6, 13 e 15
3. `~/github/porteiro_local/pyproject.toml` e `~/github/jurimetria_comum/verificar.sh`, como modelo da pilha e do gate

## Escopo

Criar:

- `pyproject.toml`
- `verificar.sh`
- `scripts/fechar_tarefa.sh`
- `.gitignore`
- `CLAUDE.md`
- `config/config_exemplo.toml`
- `src/claw_precedentes/__init__.py`
- `src/claw_precedentes/config.py`
- `src/claw_precedentes/cli.py`
- `src/claw_precedentes/registro_log.py`
- `tests/__init__.py`
- `tests/test_config.py`
- `tests/test_cli.py`
- `tests/test_guarda.py`
- pastas `docs/briefs/`, `docs/execucao/` e `tests/fixtures/`

Mover para dentro do projeto os documentos entregues pelo dono: `AGENTS_claw_precedentes.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md` na raiz; o plano versão 4 em `docs/`; os briefs 001 a 006 em `docs/briefs/`.

## Fora do escopo

Banco de dados, coleta, qualquer chamada de rede, `git init` (é do dono).

## Especificação

1. **`pyproject.toml`:**
   - nome `claw-precedentes`, versão `0.1.0`, `requires-python = ">=3.11,<3.14"`;
   - dependência única `httpx>=0.27`;
   - extra `dev` com `ruff`, `mypy` e `pytest`;
   - ruff e mypy configurados como no `porteiro_local` (linha de 100, mypy estrito), com o pacote em `src/`.
2. **`verificar.sh`:** igual ao do `jurimetria_comum`: `ruff check`, `ruff format --check`, `mypy` em `src` e `tests`, `pytest -q` e, no fim, `GATE VERDE`.
3. **`scripts/fechar_tarefa.sh <numero_brief> <arquivo>...`:**
   - roda o `verificar.sh` e para se não passar;
   - confere que `git diff --name-only` contém só os arquivos passados;
   - faz `git add` só desses arquivos, commit com a mensagem `brief NNN: <assunto>` e `push`;
   - aceita a opção `--documentos`, que faz um commit separado só com arquivos `.md`.

   O script nunca usa `git add -A`.
4. **`.gitignore`:** `dados/`, `.venv/`, caches de ferramentas. Nenhuma pasta de documentos.
5. **`CLAUDE.md`:** uma linha só: `@AGENTS_claw_precedentes.md`.
6. **Configuração:**
   - `config.py` lê `config/config.toml` com `tomllib` e, se ele não existir, usa `config/config_exemplo.toml`;
   - valida os campos e expõe `carregar_config() -> Config`, uma dataclass congelada;
   - campos: `pasta_dados` (padrão `dados`), `contato_robo` (texto, obrigatório), `intervalo_min_s` (2), `intervalo_max_s` (5), `tentativas` (3), `nivel_log` (`INFO`);
   - `config/config.toml` entra no `.gitignore`, porque guarda o contato real.
7. **`registro_log.py`:** configura o `logging` com saída em `dados/logs/claw_precedentes.log` e na tela, no nível da configuração.
8. **`cli.py`:** `python -m claw_precedentes.cli versao` mostra a versão do pacote e a pasta de dados configurada. Usa `argparse`, com subcomandos que os próximos briefs vão acrescentar.
9. **`tests/test_guarda.py`:** falha se algum arquivo versionado, fora de `dados/`:
   - tem extensão `.db`, `.sqlite`, `.xlsx` ou `.csv` fora de `tests/fixtures/`;
   - contém um caminho absoluto de máquina (`/Users/`, `/home/`);
   - contém algo com cara de segredo (`client_secret`, `token =`, `password`).

   Exceção: arquivos `.md` podem citar caminhos.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. `uv run python -m claw_precedentes.cli versao` mostra `0.1.0` e a pasta de dados.
3. Um arquivo `.db` criado de propósito fora de `dados/` faz o `test_guarda` falhar. O arquivo é apagado depois do teste manual.
4. Os documentos estão nos lugares da seção Escopo.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. Na fase 1, mostrar o conteúdo do `pyproject.toml` e do `fechar_tarefa.sh` antes de criar.

## Recomendação de execução

**Claude Sonnet 5.5.** É montagem de estrutura conhecida, sem decisão de arquitetura.
