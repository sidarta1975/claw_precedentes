# Execução do brief 005 — identificador estável

Data: 2026-11-29. Resultado: GATE VERDE (108 testes).

## O que foi feito

- `src/claw_precedentes/identificador.py`: `formar`, `formar_sem_numero`, `ler`,
  `normalizar_numero`, `normalizar_orgao`, `PartesIdentificador`,
  `IdentificadorInvalido` (com o atributo `parte` dizendo o que falhou).
- `docs/contrato_identificador_v1.md`: contrato para os consumidores.
- Testes em `tests/identificador/`: ADI ≠ ADPF, OJ de órgãos diferentes, `1.234` =
  `01234` = `1234`, ida e volta para as 18 espécies (com e sem número), órgão
  obrigatório só em OJ, tribunal e espécie fora do vocabulário.

## Decisões

- `ler` recusa identificador não normalizado (`STJ:SUMULA:01`, `TST:OJ:SDI-1:1`), para
  que só exista uma grafia válida de cada enunciado.
- Órgão informado em espécie que não numera por órgão é erro, não é ignorado.
- O formato do órgão em segmento próprio (`TST:OJ:SDI1:1`) foi registrado no CONTEXT.
