# Execução do brief 025 — STF: controle concentrado (ADI, ADC, ADO e ADPF)

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** `SEM_COLETA_AUTOMATICA` para ADI, ADC, ADO e ADPF, pelo item 2 da especificação do brief. A cobertura fica para o Pangea/BNP do CNJ (brief 032). Nenhum código novo; a lacuna está registrada em `certificacao.json` 1.9 (commit `b40e0b3`). Gate verde.

## Fase 1 — Levantamento

| Caminho | Resultado |
|---|---|
| `portal.stf.jus.br/robots.txt` | proíbe `/processos` (todas as páginas de processo, inclusive as de ADI e ADPF) |
| Página inicial do portal | ligações para repercussão geral, súmulas e pesquisa de jurisprudência; nenhuma lista de controle concentrado |
| `portal.stf.jus.br/jurisprudencia/` e mapa do site | nenhuma página de teses ou de ações de controle concentrado julgadas |
| `jurisprudencia.stf.jus.br` | aplicativo de pesquisa (Angular); o `robots.txt` devolve a página do aplicativo (conta como ausente); não é lista oficial, e o resultado depende de consulta |

## Decisão pelo brief

O item 2 da especificação diz que, sem lista oficial acessível que leve à tese ou à ementa sem passar por `/processos`, o tipo fica `SEM_COLETA_AUTOMATICA`. Não usei o aplicativo de pesquisa como fonte, porque não é uma lista oficial publicada, e coletar por ele exigiria escolher consultas.

## Decisões tomadas sem o dono

1. **A pesquisa de jurisprudência não foi usada como lista.** Ela depende de consultas montadas por quem coleta, e o brief pede lista oficial.
