# Brief 027 — Memória dos sites: desaparecimento, reaparecimento e mudança de página

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** briefs 006 a 012

## Objetivo

Fazer o coletor perceber, a cada coleta, o que sumiu ou voltou numa fonte e quando a página mudou de estrutura (plano, seção 10, passo 3). Os eventos `DESAPARECIMENTO`, `REAPARECIMENTO`, `MUDANCA_PAGINA` e `QUEBRA_COLETA` já existem no banco.

## Leitura obrigatória

`AGENTS`, plano (seções 6, 8 e 10).

## Especificação

1. **Desaparecimento:**
   - um enunciado que estava na coleta anterior completa de uma fonte e não está na atual gera `DESAPARECIMENTO`, com as duas capturas;
   - o enunciado continua no banco, porque nada é apagado;
   - só conta coleta concluída: coleta com erro ou parcial não gera desaparecimento.
2. **Reaparecimento:** um enunciado com `DESAPARECIMENTO` que volta gera `REAPARECIMENTO`.
3. **Mudança de página:**
   - a estrutura de cada fonte vira uma impressão digital (por exemplo a sequência de etiquetas e classes dos blocos lidos, sem o texto);
   - se a estrutura mudar, entra `MUDANCA_PAGINA` com a impressão antiga e a nova;
   - se, além disso, o número de itens lidos cair mais de 10% sem aviso de cancelamento, a coleta daquela fonte é suspensa: `QUEBRA_COLETA`, nada é gravado e o motivo aparece no comando de situação (brief 028).
4. **Função comum em `registro.py`**, usada por todas as fontes, com teste em cada uma.

## Aceite

1. Gate verde.
2. Testes simulando sumiço, volta, mudança de estrutura e queda de itens.
3. Uma coleta real de cada fonte existente sem nenhum evento novo, se nada mudou.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Opus 5.5.** Toca todas as fontes.
