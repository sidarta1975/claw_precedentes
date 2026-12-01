# Execução do brief 017 — Onda 4: TJRJ, TJMG, TJRS e TJPR

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:**

| Tribunal | Súmulas | IRDR | IAC |
|---|---|---|---|
| **TJMG** | **93 coletadas** (10 canceladas, 2 alteradas) | não coletado: RUPE é formulário JSF que só mostra resultado após pesquisa | idem |
| **TJRS** | `SEM_COLETA_AUTOMATICA`: o PDF está em `/static/`, proibido pelo `robots.txt` | **38 coletados** | **6 coletados** |
| **TJRJ** | `SEM_COLETA_AUTOMATICA`: o certificado TLS de `www.tjrj.jus.br` não pôde ser verificado (cadeia incompleta) | idem | idem |
| **TJPR** | sem fonte coletável: a página de súmulas não traz as súmulas no HTML (carregadas por script) | **parado**: página em texto corrido | idem |

Enunciados de turmas não foram coletados (padrão, item 3). Gate verde.

## Fase 1 — Levantamento

### Acesso

| Domínio | `robots.txt` | Observação |
|---|---|---|
| `www.tjrj.jus.br` | não lido | `CERTIFICATE_VERIFY_FAILED` em duas tentativas. A verificação de certificado não foi desligada. |
| `www.tjmg.jus.br` | 200; proíbe só páginas específicas de notícias e magistratura | — |
| `rupe.tjmg.jus.br` | lido pelo cliente no salto | — |
| `www.tjrs.jus.br` | 200; `User-Agent: *` proíbe `/static/`, `/site/`, `/download/` e outros | — |
| `www.tjpr.jus.br` | 200, sem proibições | — |

### Fontes

| Tribunal | Tipo | Fonte | Total | Situação |
|---|---|---|---|---|
| TJMG | súmulas | PDF "Todos os enunciados – até 93 – NOVEMBRO 2026", ligado em `lista-de-sumulas.htm` | 93 cabeçalhos "ENUNCIADO n", sem lacunas | marca no cabeçalho: CANCELADO (10), ALTERADO (2) |
| TJMG | IRDR e IAC | `rupe.tjmg.jus.br/…/consultarIrdrIacAdmitidos.rupe` | — | página JSF com "Nenhum resultado" até enviar o formulário de pesquisa com sessão |
| TJRS | súmulas | `/static/2020/08/Sumulas_TJ_atual_12_08_2020.pdf` | — | proibido pelo `robots.txt` |
| TJRS | IRDR | `/institu/nurer/irdr.php` | 38 tabelas, temas 1 a 38 | Trânsito julgado (25), Acórdão publicado … (12), Admitido (1) |
| TJRS | IAC | `/institu/nurer/iac.php` | 6 tabelas | Trânsito julgado (5), Acórdão publicado (mérito) (1) |
| TJPR | IRDR | `/nugep-irdr-admitidos` | — | texto corrido "IRDR 1 - SITUAÇÃO … Questão submetida a julgamento: … Decisão: …" |
| TJPR | súmulas | `/jurisprudencia-sumulas` | — | sem as súmulas no HTML |

**Aviso na página do TJRS:** a própria página diz que os dados dos IRDR também estão no eproc ("Precedentes Qualificados") e no BNP. Usei a página pública, que continua publicada e completa. A data de captura fica registrada.

## Fase 2 — Crítica

1. **TJMG.**
   - O verbete vai do cabeçalho "ENUNCIADO n" até a linha "Órgão Julgador", presente nos 93 enunciados. O resto vai para `detalhes`.
   - O número impresso da página (primeira linha) sai.
   - As canceladas mantêm o texto publicado, com a situação "CANCELADO".
2. **TJRS.**
   - **Leitura das células:** rótulo em `td.cor-celula` seguido do valor. A página tem `<td>` sem fechamento; um novo `<td>` ou `</tr>` fecha a célula aberta, como no HTML.
   - **Tese "-":** um campo de tese só com traço ("-", no IRDR 38, "Admitido") é tese vazia, e o texto fica a questão (`QUESTAO`).
   - **Situações (família `TJ`):** "Trânsito julgado" e "Acórdão publicado …" → `vigente`; "Admitido" → `afetado`, como na tabela do padrão.
3. **TJRJ.** Desligar a verificação de certificado enfraqueceria a segurança da coleta. Fica sem coleta, com o motivo registrado.

## Parada — TJPR IRDR (`AGENTS` 7.1, item 3)

A página `/nugep-irdr-admitidos` descreve cada IRDR em texto corrido: situação no título e "Questão submetida a julgamento:" e "Decisão:" no mesmo bloco, às vezes com a tese do STJ citada dentro da decisão. Separar tese, questão e decisão exigiria regra por item.

**Pergunta ao dono:** guardar o bloco inteiro de cada IRDR, esperar o Pangea/BNP ou aprovar regra própria?

## Fase 3 — Implementação

**Criados:**
- `src/claw_precedentes/fontes/tjmg_sumulas.py`
- `src/claw_precedentes/fontes/tjrs_temas.py` (apoio comum)
- `src/claw_precedentes/fontes/tjrs_irdr.py`
- `src/claw_precedentes/fontes/tjrs_iac.py`

**Alterados:**
- `src/claw_precedentes/cli.py`: `coletar tjmg-sumulas|tjrs-irdr|tjrs-iac`.
- `src/claw_precedentes/vocabularios/conversao_situacao.json`: versão 1.13. Na família `TJ` entram os prefixos "trânsito julgado", "acórdão publicado", "admitido", "cancelado" e "alterado", e o literal sem marca do TJMG.

## Fase 4 — Testes

**Criados:**
- `tests/fontes/test_tjmg.py`, com 2 testes:
  - coleta, cancelado, detalhes com continuação de página e segunda coleta;
  - enunciado sem "Órgão Julgador".
- `tests/fontes/test_tjrs.py`, com 2 testes:
  - IRDR com tese, com "-", com assuntos e com `td` sem fechamento;
  - IAC.
- Fixtures em `tests/fixtures/tjmg/` e `tests/fixtures/tjrs/`.

```
299 passed in 4.33s
GATE VERDE
```

## Fase 5 — Certificação

| Fonte | Pedidos | 1ª coleta | 2ª coleta |
|---|---|---|---|
| `tjmg-sumulas` | página e PDF (139 páginas) | 93 enunciados e versões | 0 novos |
| `tjrs-irdr` | 1 página | 38 (37 teses, 1 questão) | 0 novos |
| `tjrs-iac` | 1 página | 6 teses | 0 novos |

**Conferência por um segundo método:**
- TJMG 1, 4 e 93: o PDFKit contém o texto, salvo espaços.
- TJRS IRDR 1 e 20 e IAC 6: o texto aparece no HTML original, lido por expressão regular.

| Tribunal | Tipo | Nível |
|---|---|---|
| TJMG | `SUMULA` | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | `IRDR`, `IAC` | `CERTIFICADO_COM_RESSALVAS` (página que remete ao eproc e ao BNP) |
| TJRS | `SUMULA` | `SEM_COLETA_AUTOMATICA` (2026-12-01, `robots.txt`) |
| TJRJ | todos | `SEM_COLETA_AUTOMATICA` (2026-12-01, certificado TLS não verificável) |
| TJMG | `IRDR`, `IAC` | não coletado (JSF com sessão) |
| TJPR | `IRDR` | parado (pergunta acima) |
| TJPR | `SUMULA`, `IAC` | sem fonte estática encontrada |

## Decisões tomadas sem o dono

1. **TJRJ:** a verificação TLS não foi desligada.
2. **TJMG:** o verbete termina em "Órgão Julgador"; as canceladas mantêm o texto.
3. **TJRS:** a tese "-" conta como vazia, e o texto fica a questão.
4. **TJRS:** usei a página pública, embora ela remeta ao eproc e ao BNP.
5. **TJMG IRDR e IAC:** não coletados, porque o RUPE é um formulário JSF com sessão.

## Pendências

- **TJPR IRDR:** resposta do dono.
- **IRDR e IAC do TJMG, súmulas e IAC do TJPR, e o TJRJ inteiro:** Pangea/BNP (brief 032) ou nova decisão.
- **Súmulas do TJRS:** o PDF de 2020 está em área proibida pelo `robots.txt`.


## Retomada (2026-12-01)

As paradas deste brief foram resolvidas pelas decisões do dono de 2026-12-01. Ver `docs/execucao/execucao_retomada_paradas_2026-12-01.md`.
