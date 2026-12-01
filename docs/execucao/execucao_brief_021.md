# Execução do brief 021 — Onda 8: Tribunais de Justiça de pequeno porte

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** 30 enunciados de 2 tribunais: 19 IRDR da TJPB e 11 IRDR da TJAM. Os outros 9 TJs ficaram assim:
- **Bloqueados por `robots.txt`:** TJRN, TJSE e TJAP.
- **Pendência técnica:** TJAL, TJPI, TJRO, TJTO, TJAC e TJRR, cujos portais montam o conteúdo por script ou não publicam listas no HTML.
- **Pendências na própria TJAM:** IAC e súmulas.
- **Não encontrados:** súmulas e IAC da TJPB.

Gate verde (385 testes). Banco depois do brief: 9.963 enunciados, 9.870 versões, 12.252 eventos e 179 saltos.

| Tribunal | Súmulas | IRDR | IAC |
|---|---|---|---|
| **TJPB** | não encontradas | **19** (13 com tese) | página vazia |
| TJRN | `robots.txt` | idem | idem |
| TJAL | portal JavaScript | idem | idem |
| TJPI | portal com verificação de navegador | idem | idem |
| TJSE | `robots.txt` | idem | idem |
| TJRO | sem lista no HTML (só pesquisa de jurisprudência) | idem | idem |
| **TJAM** | pendência técnica (artigos por ramo) | **11** (9 com tese) | pendência técnica |
| TJTO | sem lista no HTML | idem | idem |
| TJAC | tabela montada por script | não levantado em detalhe | idem |
| TJAP | `robots.txt` | idem | idem |
| TJRR | página só com normas | idem | idem |

| Commit | Conteúdo |
|---|---|
| `9e73212` | IRDR da TJPB |
| `6e27b08` | IRDR da TJAM e lacunas em `certificacao.json` 1.6 |

## Fase 1 — Levantamento

**Páginas iniciais:** li as 11, procurando links de súmulas, NUGEP, precedentes, IRDR e IAC.

**Fontes escolhidas:**

| Fonte | Endereço | Formato |
|---|---|---|
| IRDR da TJPB | `/nugep/irdr` | cada tema é um `<h3>Tema n</h3>` com uma tabela de cinco rótulos: Processo, Matéria Discutida, Situação, Decisões e Teses |
| IRDR da TJAM | `/consultas-nugep/irdr-nugep?showall=1` | artigo Joomla paginado; com `showall=1` vem inteiro; uma tabela por tema, com pares de rótulo (`th`) e valor (`td`) |

## Fase 2 — Crítica

- **Sem regra nova de site.** As duas fontes são tabelas de rótulo e valor; o texto é o valor da célula, por `html_v1` e corte das pontas.
- **Erro corrigido na TJAM.** A primeira coleta gravou como tese o traço "-" que o site usa para "ainda não há" (IRDR 10 e 11).
  - **Regra:** passou a tratar o traço sozinho como vazio.
  - **Nova coleta:** gravou as versões certas, com a questão.
  - **Marcação:** as duas versões erradas (9867 e 9868) receberam `REVISAO_HUMANA` "erro de extração corrigido" pelo comando `marcar-erro-extracao`. A exportação (brief 029) vai ignorá-las.

## Fase 4 — Testes

| Arquivo | Testes |
|---|---|
| `tests/fontes/test_tjpb.py` | 2 |
| `tests/fontes/test_tjam.py` | 2; o fixture cobre o traço como vazio e o rótulo da questão no singular |

## Fase 5 — Certificação

**Gate:** `385 passed`, `GATE VERDE`.

| Fonte | Lidos | Saltos | 2ª coleta | Conferência (`textutil`) |
|---|---|---|---|---|
| `tjpb-irdr` | 19 | 0 | zerada | 1, 10, 19: contidos |
| `tjam-irdr` | 11 | 0 | zerada, depois da correção | 1, 6 e 11 contidos; o 11 era a versão errada "-", depois corrigida |

**Situações:**
- **TJPB:** os literais são frases longas ("Na Sessão realizada no dia …"). Só "Admitido…" e "Acórdão de mérito publicado…" convertem pelos prefixos da família TJ; as demais ficam sem conversão.
- **TJAM:** "Trânsito em Julgado" e "Admitido" convertem pelos prefixos existentes.

## Pendências

- **Bloqueados:** TJRN, TJSE e TJAP.
- **Pendências técnicas:**
  - TJAL, TJPI, TJRO, TJTO e TJRR, por portal em JavaScript ou sem listas no HTML;
  - TJAC, por tabela de súmulas carregada por script e página do NUPAC a levantar;
  - TJAM, por IAC e súmulas.

## Decisões tomadas sem o dono

1. **`showall=1` na TJAM.** É o parâmetro público do Joomla que mostra o artigo inteiro numa só página. Não contorna nada; evita 13 pedidos.
2. **Traço como vazio na TJAM.** Duas versões gravadas com "-" foram marcadas como erro de extração, e a correção já está no banco.
3. **TJAM IAC e súmulas ficaram como pendência,** para não estender o brief. O artigo de IAC tem outra estrutura, e as súmulas estão em vários artigos por ramo do direito.
4. **Tribunais sem lista no HTML ficaram como pendência técnica,** e não como parada, porque não há bloqueio nem dúvida de regra.
