# Brief 002 — Código copiado do jurimetria_comum

**Projeto:** `claw_precedentes` · **Data:** 2026-11-28 · **Depende de:** brief 001

## Objetivo

Copiar para o projeto as peças do `jurimetria_comum` que o coletor vai usar: comparação de textos quase iguais e chamada a modelo local. Cada cópia leva cabeçalho de origem e versão, e as versões copiadas ficam registradas.

## Por que

A família de projetos copia o código comum em vez de importar, para que nenhum projeto quebre quando o comum muda. Copiar agora, sem uso ainda, deixa a versão registrada e testada antes de os módulos de duplicidade e classificação dependerem dela.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `~/github/jurimetria_comum/README.md`, `AGENTS.md` e `docs/guia_adocao.md`
3. `~/github/jurimetria_comum/scripts/cabecalho_copia.py`, se existir

## Escopo

Criar em `src/claw_precedentes/comum/`:

- `__init__.py`
- `texto/__init__.py`, `texto/normalizacao.py`, `texto/shingles.py`, `texto/minhash.py`, `texto/lsh.py`
- `llm/__init__.py`, `llm/provedor.py`, `llm/json_reparo.py`, `llm/falso.py`, `llm/extracao.py`
- `VERSOES_COPIADAS.toml`

Criar também:

- `tests/comum/test_texto_copiado.py`
- `tests/comum/test_llm_copiado.py`

## Fora do escopo

- Qualquer uso dessas peças. Elas só são usadas a partir dos briefs de duplicidade e de classificação.
- Os subpacotes `ddl` e `esquemas`, que entram com a exportação para jurimetria.
- Alterar o `jurimetria_comum`.

## Especificação

1. Copiar os arquivos listados, mais as dependências internas que eles importarem dentro do mesmo subpacote (por exemplo, `texto/minhash.py` importa `texto/shingles.py`). Se aparecer dependência fora de `texto` e `llm`, parar e reportar.
2. Trocar só os imports para o caminho novo (`claw_precedentes.comum.texto...`). Nenhuma outra mudança de código.
3. Cabeçalho em cada arquivo, pelo `cabecalho_copia.py` do `jurimetria_comum` se ele existir, ou à mão no mesmo formato:
   - a primeira linha original (`# jurimetria_comum/<subpacote>/<arquivo>.py — v<VERSAO>`);
   - uma linha `# copiado para claw_precedentes em 2026-11-28 do commit <hash curto do jurimetria_comum>`.
4. `VERSOES_COPIADAS.toml`: para cada subpacote, a `VERSAO` de origem, o commit do `jurimetria_comum` e a data da cópia.
5. Copiar os testes de origem correspondentes, quando existirem, com os imports trocados. Se não existirem, escrever testes mínimos:
   - `minhash.assinar` + `similaridade` dão 1,0 para textos iguais e menos de 1,0 para textos diferentes;
   - o `ProvedorFalso` devolve a resposta programada;
   - `json_reparo.carregar` repara um JSON com vírgula final.
6. Se o `jurimetria_comum` exigir `numpy` ou `scikit-learn` em alguma das peças, usar só o caminho da biblioteca padrão. O extra opcional não entra.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Todo arquivo em `src/claw_precedentes/comum/` tem as duas linhas de cabeçalho.
3. `VERSOES_COPIADAS.toml` tem a versão e o commit de `texto` e de `llm`.
4. O relatório de execução registra a adoção. A atualização do `mapa_modulo_projeto.md` do `jurimetria_comum` fica para uma sessão daquele projeto e é listada como pendência.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. Na fase 1, listar os arquivos de origem, suas dependências internas e o commit do `jurimetria_comum` que será copiado.

## Recomendação de execução

**Claude Sonnet 5.5.** É cópia mecânica com troca de imports.
