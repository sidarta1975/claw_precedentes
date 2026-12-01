# Execução do brief 016 — Onda 3: TRT2, TRT15, TRT1, TRT3 e TRT4

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7). Fechamento por tribunal.

**Resultado até aqui:**

| Tribunal | Situação |
|---|---|
| **TRT4** | súmulas (142) e teses jurídicas prevalecentes (9) coletadas; IRDR e IAC não coletados (ver abaixo) |
| **TRT1** | `SEM_COLETA_AUTOMATICA`: o `robots.txt` responde 403 |
| **TRT2** | **parado** (pergunta ao dono abaixo); IRDR e IAC só num painel Power BI |
| **TRT15** | levantamento feito; coleta ainda não feita. IRDR e IAC estão em `pje.trt15.jus.br`, que responde 403 no `robots.txt` e fica proibido. |
| **TRT3** | levantamento iniciado; coleta ainda não feita |

## Fase 1 — Proposta (levantamento)

### Acesso

| Domínio | `robots.txt` |
|---|---|
| `www.trt4.jus.br` | 200; proíbe só `/portais/vox`, pautas e outras áreas que não são usadas aqui |
| `pje.trt4.jus.br` | 404 (ausente) |
| `www.trt1.jus.br` | **403**: proibição total, como no TSE |
| `ww2.trt2.jus.br` | 200; proíbe só as pastas do TYPO3 |
| `trt15.jus.br` | 200, padrão do Drupal |
| `pje.trt15.jus.br` | **403** (CloudFront "The request could not be satisfied"): proibição total |
| `portal.trt3.jus.br` | 200 |

Nenhum desafio anti-robô nas páginas lidas.

### TRT4

| Tipo | Fonte | Total | Maior número | Situação |
|---|---|---|---|---|
| Súmulas | `/portais/trt4/sumulas`, HTML, modelo "Orientacao" | 142 blocos | 142 | parênteses no cabeçalho: (Cancelada pela …), (Alterada pela …), (Revisa a Súmula nº …), (Revisada pela Súmula nº …); às vezes dois juntos |
| Teses jurídicas prevalecentes | `/portais/trt4/tese-juridica-prevalecente`, mesmo modelo | 9 | 9 | 1 cancelada |
| IRDR | `pje.trt4.jus.br/precedentesWeb/…/TemaLista.seam?tipo=IRDR` | — | — | aplicação JSF: a lista padrão mostra só os temas ainda não decididos; os decididos exigem enviar o formulário "Exibir os já decididos" com estado de sessão |
| IAC | `/portais/trt4/iac` e o mesmo `precedentesWeb` | — | — | idem |

**IRDR e IAC do TRT4:**
- O cliente não mantém sessão nem cookies, por regra (brief 009). Por isso a lista completa não sai de forma confiável.
- A lista parcial (só os não decididos) daria um acervo incompleto.
- Ficam como pendência, a ser coberta pelo Pangea/BNP ou por decisão do dono.

### TRT2

| Tipo | Fonte | Achado |
|---|---|---|
| Súmulas | `/jurisprudencia/…/trt2-jurisprudencia-consolidada/sumulas` | HTML estático, 78 parágrafos. Cada um traz, no mesmo `<p>`: número e título em negrito, ato entre parênteses, a marca "Cancelada pela …" no meio do texto, o verbete e o link "Precedentes". O número de segmentos varia de 2 a 7. As súmulas 4, 5 e 35 têm rótulo em formato diferente. |
| Teses jurídicas prevalecentes | `…/teses-juridicas-prevalecentes` | outra marcação, também com "Cancelada" no meio |
| IRDR e IAC | `…/temas-e-precedentes/trt2-irdr` e `trt2-iac` | redirecionam para um painel Power BI (`app.powerbi.com`), que só funciona com JavaScript |

## Parada — TRT2 (`AGENTS` 7.1, item 3)

O recorte do verbete das súmulas e teses do TRT2 exigiria regra por súmula. Não dá para separar título, ato, marca de cancelamento e verbete com uma regra única dentro de `html_v1` mais corte de pontas.

**Pergunta ao dono:** como tratar o TRT2?
- (a) Guardar o parágrafo inteiro de cada súmula como texto, com título e atos dentro.
- (b) Esperar o Pangea/BNP (brief 032).
- (c) Aprovar uma regra de recorte específica para esta página.

## Fase 2 — Crítica (TRT4)

1. **Situação literal.** Quando o cabeçalho traz mais de um parêntese, vale o último, como na regra do TST (brief 010). O cabeçalho inteiro vai para `cabecalho_situacao`.
2. **Conversões (família `TRT`).**
   - "(Cancelada …" → `cancelado`;
   - "(Alterada …" → `alterado`;
   - "(Revisada pela …" → `revisado`;
   - "(Revisa a Súmula …" → `vigente`: é a súmula que revê outra e continua em vigor, como a regra do TST para quem recebe parte aglutinada;
   - sem marca → `vigente`.
3. **Espécies.** `SUMULA` e `TESE` da família `TRT` entram sem nível, como o padrão de coleta (item 5) manda.
4. **Código do tribunal.** É `TRT04`, como no vocabulário `court_name`. Os identificadores ficam `TRT04:SUMULA:<n>` e `TRT04:TESE:<n>`.

## Fase 3 — Implementação (TRT4)

**Criados:**
- `src/claw_precedentes/fontes/trt4_orientacoes.py` (apoio comum)
- `src/claw_precedentes/fontes/trt4_sumulas.py`
- `src/claw_precedentes/fontes/trt4_teses.py`

**Alterados:**
- `src/claw_precedentes/cli.py`: `coletar trt4-sumulas|trt4-teses`.
- `tests/vocabulario/test_vocabulario.py`: o teste de "família sem tabela de situação" usava `TRT`, que passou a ter tabela; agora usa `TRE`.
- `src/claw_precedentes/vocabularios/conversao_situacao.json`: versão 1.10, com a família `TRT`.
- `src/claw_precedentes/vocabularios/conversao_especie.json`: versão 1.6, com `SUMULA` e `TESE` / `TRT`.

## Fase 4 — Testes

**Criados:** `tests/fontes/test_trt4.py`, com 6 testes, e as fixtures `tests/fixtures/trt4/`. Os testes cobrem:
- último parêntese;
- súmulas com marca dupla e com mais de um parágrafo;
- teses com itens;
- bloco fora do padrão;
- desafio e inspeção;
- conversões.

```
291 passed in 3.79s
GATE VERDE
```

## Fase 5 — Certificação (TRT4)

| Fonte | 1ª coleta | 2ª coleta |
|---|---|---|
| `trt4-sumulas` (1 pedido) | 142 enunciados e versões, 0 saltos, 0 erros | 0 novos |
| `trt4-teses` (1 pedido) | 9 enunciados e versões | 0 novos |

**Situação:**

| Tipo | `vigente` | `cancelado` | `alterado` | `revisado` |
|---|---|---|---|---|
| Súmulas | 99 | 35 | 5 | 3 |
| Teses | 8 | 1 | — | — |

**Conferência por um segundo método:** expressão regular e `html.unescape` sobre o original guardado.
- Súmulas 1, 70 e 142: iguais.
- Teses 1, 5 e 9: iguais.
- Na tese 9, o verbete tem `<span>` internos. A primeira versão da conferência cortou no primeiro `</span>` e acusou diferença; refeita até o fechamento do bloco, deu igual. O texto guardado estava certo.

| Tribunal | Tipo | Nível |
|---|---|---|
| TRT4 | `SUMULA`, `TESE` | `CERTIFICADO_COM_RESSALVAS` |
| TRT4 | `IRDR`, `IAC` | não coletado (aplicação JSF com sessão) |
| TRT1 | todos | `SEM_COLETA_AUTOMATICA` (2026-12-01, `robots.txt` 403) |
| TRT15 | `IRDR`, `IAC` | `SEM_COLETA_AUTOMATICA` (2026-12-01, `pje.trt15.jus.br/robots.txt` 403) |
| TRT2 | `SUMULA`, `TESE` | parado: pergunta ao dono |
| TRT2 | `IRDR`, `IAC` | sem fonte coletável (painel Power BI) |

## Decisões tomadas sem o dono

1. **Último parêntese** como situação literal do TRT4.
2. **"(Revisa a Súmula …)" → `vigente`.**
3. **IRDR e IAC do TRT4 não coletados.** A lista sem sessão é incompleta, e não se usou formulário com sessão.
4. **Pangea do TRT4 (`pangea.trt4.jus.br`).** É a "Consulta de Precedentes Qualificados", com páginas por órgão, e aparece nos portais do TRT2 e do TRT4. Não foi usado, porque o uso do Pangea é assunto do brief 032 e depende do dono. Fica registrado como possível fonte de cobertura.

## Pendências

- **TRT2:** resposta do dono à parada.
- **TRT15** (súmulas em PDF compilado de 15/06/2026; teses prevalecentes em atos em PDF) e **TRT3** (páginas de súmulas, teses prevalecentes, IRDR e IAC): coleta a fazer na continuação deste brief.
- **IRDR e IAC do TRT4, TRT2 e TRT15:** Pangea/BNP ou decisão do dono.
