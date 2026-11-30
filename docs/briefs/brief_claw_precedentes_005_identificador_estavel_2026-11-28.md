# Brief 005 — Identificador estável do enunciado

**Projeto:** `claw_precedentes` · **Data:** 2026-11-28 · **Depende de:** brief 003

## Objetivo

Implementar a regra única que forma e lê o identificador estável de cada enunciado, com testes para os casos de colisão. O formato fica congelado a partir deste brief.

## Por que

O identificador liga todas as versões de um enunciado e é o `external_id` que os consumidores recebem. Se dois enunciados diferentes tivessem o mesmo identificador (ADI 1234 e ADPF 1234, por exemplo), as histórias deles se misturariam. Se o formato mudasse depois, todos os consumidores teriam de migrar.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seção 7.3
3. `src/claw_precedentes/vocabularios/especie.json` e `court_name.json`

## Escopo

Criar:

- `src/claw_precedentes/identificador.py`
- `tests/test_identificador.py`
- `docs/contrato_identificador_v1.md`

## Fora do escopo

Gravação no banco (brief 006).

## Especificação

1. **Formato congelado:** `TRIBUNAL:ESPECIE:NUMERO`, ou `TRIBUNAL:ESPECIE:ORGAO:NUMERO` quando a espécie numera por órgão (`numera_por_orgao: true` em `especie.json`). Exemplos:
   - `STJ:SUMULA:479`
   - `STF:TEMA_RG:1234`
   - `STF:ADI:1234` e `STF:ADPF:1234`
   - `TST:OJ:SDI1:1` e `TST:OJ:SDI2:1`
   - `TRU4:SUMULA:12`

   O plano mostra `TST:OJ_SDI1:1`; este brief troca por um segmento próprio para o órgão, porque assim a leitura do identificador não depende de saber onde termina a espécie. A mudança vai registrada no `CONTEXT`.
2. **Regras de cada parte:**
   - **tribunal:** um código de `court_name.json`;
   - **espécie:** um código de `especie.json`;
   - **órgão:** maiúsculas, só letras e números, sem espaço nem acento (`SDI-1` vira `SDI1`);
   - **número:** só dígitos, sem pontos nem zeros à esquerda (`1.234` e `01234` viram `1234`). Sufixo de letra, quando existir na fonte (por exemplo `12-A`), vira `12A`.
3. **Enunciado sem número:** `TRIBUNAL:ESPECIE[:ORGAO]:SN-AAAAMMDD-xxxxxxxx`, com a data de publicação e os 8 primeiros caracteres hexadecimais do SHA-256 do texto padronizado da **primeira** redação. Esse identificador não muda quando surgem redações novas.
4. **Funções:**
   - `formar(court_name, especie, numero, orgao=None) -> str`;
   - `formar_sem_numero(court_name, especie, data_publicacao, sha256_primeira_redacao, orgao=None) -> str`;
   - `ler(external_id) -> PartesIdentificador`, uma dataclass com tribunal, espécie, órgão, número e o indicador "sem número";
   - `normalizar_numero(texto) -> str`.

   Valores inválidos levantam `IdentificadorInvalido`, com a parte que falhou.
5. **`docs/contrato_identificador_v1.md`:** o formato, as regras e os exemplos, versão 1. É o documento que os consumidores vão ler.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Testes:
   - ADI e ADPF de mesmo número dão identificadores diferentes;
   - OJs de órgãos diferentes com o mesmo número dão identificadores diferentes;
   - `1.234`, `01234` e `1234` dão o mesmo identificador;
   - `ler(formar(...))` devolve as mesmas partes, para todas as espécies;
   - espécie com `numera_por_orgao` e sem órgão levanta erro;
   - tribunal ou espécie fora do vocabulário levantam erro.

## Execução em 5 fases

Seguir `AGENTS_claw_precedentes.md`, seção 7. Na fase 1, listar os exemplos que viram teste.

## Recomendação de execução

**Claude Sonnet 5.5.** A regra está toda definida aqui; o trabalho é implementar e testar.
