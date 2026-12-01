# Execução do brief 024 — STF: temas de repercussão geral sem tese

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** os 163 temas registrados como salto na lista de teses foram coletados pela página pública de cada tema. Nenhum faltou.
- **Texto:** a descrição do tema, gravada como `QUESTAO`.
- **Saltos:** cada um ganhou um evento `LIGACAO` com o tema coletado; nenhum salto foi apagado.
- **Coletas:** a segunda coleta foi zerada.
- **Gate:** verde (389 testes).

| Commit | Conteúdo |
|---|---|
| `661ee8c` | `fontes/stf_temas_sem_tese.py`, testes, CLI e prefixo STF "cancelado" |

## Fase 1 — Levantamento

- **`robots.txt` do portal do STF:** só proíbe `/processos`.
- **Página do tema:** `/jurisprudenciaRepercussao/tema.asp?num=<n>` é permitida. Ela é montada por classes CSS: `tema-numero`, `tema-titulo-link`, `tema-descricao`, `tema-assuntos` e campos rotulados (`div.tema-campo` seguido de `<p>`). Os campos são leading case, ministro, repercussão geral, data da repercussão geral e situação.
- **Link do leading case:** aponta para `/processos`, que é proibido, e não foi seguido.

## Fase 2 — Crítica

- **Texto:** a descrição, sem o rótulo "Descrição:", por `html_v1` e corte das pontas. É a questão do tema, como o brief pede.
- **Campos:** título, assuntos e os campos rotulados vão literais para `campos_fonte_json`.
- **Ordem da gravação:** a fonte lê todas as páginas, confere a estrutura (memória dos sites, brief 027) e só então grava. Assim, numa suspensão, nada é gravado.
- **Ordem no `coletar todas`:** a fonte roda logo depois da lista de teses, porque usa os saltos que ela registra.

## Fase 5 — Certificação

- **Gate:** `389 passed`, `GATE VERDE`.
- **Primeira coleta:** 163 lidos, 163 enunciados e versões novas, 163 `LIGACAO`, nenhuma falta. Houve um 504 no tema 1124, resolvido na segunda tentativa do cliente.
- **Segunda coleta:** zerada.
- **Conferência pelo `textutil`:** os temas 38, 500 e 1454 estão contidos na página capturada.

**Situações:**

| Literal | Temas | Conversão |
|---|---|---|
| "Acórdão de Repercussão Geral publicado - Publicado em …" | 111 | sem conversão |
| "Cancelado" | 22 | `cancelado` (prefixo novo da família STF; aplicado com `reconverter-situacao STF`, 22 `MUDANCA_SITUACAO`) |
| "Mérito julgado" | 7 | sem conversão |
| "Trânsito em Julgado - …" | 15 | sem conversão |
| "Acórdão de mérito publicado …" | 4 | sem conversão |
| "Analisada Preliminar de Repercussão Geral" | 2 | sem conversão |

## Decisões tomadas sem o dono

1. **Só "Cancelado" ganhou conversão.** Os demais literais de tema sem tese não dizem, por si, se há tese em vigor, e "Acórdão de Repercussão Geral publicado" pode reconhecer ou negar a repercussão geral. Ficam sem `precedent_status`, como manda a observação da tabela de conversão.
2. **Uma `LIGACAO` por salto,** gravada uma única vez, com o id do salto e o número do tema.
