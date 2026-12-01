# Execução do brief 020 — Onda 7: TRTs de médio porte

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:** 854 enunciados de 8 TRTs. Quase tudo veio pelo Pangea do TRT4, que o dono autorizou como fonte (decisão 1 de 2026-12-01). As teses prevalecentes do TRT6 vieram da página oficial.

| Tribunal | Súmulas | Teses prevalecentes | IRDR | IAC |
|---|---|---|---|---|
| TRT09 | 100 (1 sem texto, 2 saltos) | 16 | 29 | 16 |
| TRT05 | 85 | não encontradas | 28 | 4 |
| TRT12 | 136 | não encontradas | 35 | 1 |
| TRT06 | aguardando (página irregular, sem Pangea) | **3 (página oficial)** | 10 (6 saltos) | não encontrado |
| TRT18 | 69 | 9 | 54 | 1 (1 salto) |
| TRT10 | 81 (1 salto) | não encontradas | 11 | 1 |
| TRT07 | 12 | 4 | 23 | 17 |
| TRT08 | 66 | não encontradas | 31 | 12 |

- **Coletas:** a segunda coleta foi zerada nos 26 pares.
- **Gate:** verde (381 testes).
- **Nível:** `CERTIFICADO_COM_RESSALVAS`.
- **Banco depois do brief:** 9.933 enunciados, 9.838 versões, 12.218 eventos e 179 saltos.

| Commit | Conteúdo |
|---|---|
| `d139e3d` | teses do TRT6, 25 pares do Pangea no `coletar todas` e lacunas em `certificacao.json` 1.5 |

## Fase 1 — Levantamento

**Pangea, só leitura:** inspecionei os 32 pares (8 órgãos × 4 espécies) com `coletar-pangea --inspecionar`. Os que voltaram vazios:
- teses do TRT5, do TRT12, do TRT6, do TRT10 e do TRT8;
- súmulas do TRT6;
- IAC do TRT6.

**Sites oficiais:**

| Site | Resultado |
|---|---|
| `www.trt6.jus.br` | súmulas e teses prevalecentes em HTML |
| `www.trt5.jus.br` | HTTP 403 |
| `www.trt10.jus.br` | `robots.txt` proíbe |
| `portal.trt12.jus.br` | só a página de súmulas (o Pangea já tem as 136) e normas; sem teses prevalecentes |
| `www.trt8.jus.br` | súmulas e teses de IRDR e IAC (o Pangea já tem); sem teses prevalecentes |

**Fonte de cada par:**
- **Pangea:** onde tem dados, como nos TRT1, TRT2 e TRT3 do brief 016;
- **Página oficial:** só onde o Pangea não tem e a página permite uma regra única (teses do TRT6).

## Fase 2 — Crítica

- **Súmulas do TRT6.** Não há regra única:
  - as súmulas 33 a 35 não têm o título no padrão;
  - as 10 e 15 aparecem duas vezes (redação antiga e nova);
  - o Pangea não as tem.

  Pela decisão 2 do dono (b, esperar o Pangea), ficam aguardando, sem parada nova.
- **Teses do TRT6.** Regra `trt6_teses_v1`: o título em `<strong>` sai do texto, e o parágrafo seguinte (resolução e processo) vai para os campos. Testada nas 3 teses reais.
- **Situações.** Os literais do Pangea variam muito: "EM VIGOR", "Em Vigor", textos de publicação, "Transitado em julgado em …". Quando nenhum prefixo da família TRT casa, ficam sem conversão. Nenhuma situação foi deduzida do sentido do texto.

## Fase 3 — Implementação

| Arquivo | Conteúdo |
|---|---|
| `fontes/trt6_teses.py` | teses prevalecentes do TRT6, gravadas pelo módulo comum `tru_teses` |
| `cli.py` | `trt6-teses` e 25 pares `pangea:<órgão>:<espécie>` no `coletar todas` |
| `vocabularios/conversao_situacao.json` | 1.27: "sem marca" das teses do TRT6 |
| `vocabularios/certificacao.json` | 1.5: lacunas desta onda |
| `tests/fontes/test_trt6.py` | 2 testes |

## Fase 5 — Certificação

**Gate:** `381 passed`, `GATE VERDE`.

**Coletas:**
- **Pangea:** 25 pares em duas rodadas. A primeira gravou 851 enunciados e 10 saltos; a segunda não gravou nada.
- **Teses do TRT6:** 3 na primeira coleta, segunda zerada.
- **Divergências:** nenhuma.

**Conferência por segundo método:**

| Itens | Método | Resultado |
|---|---|---|
| teses 1, 2 e 3 do TRT6 | `textutil` | contido |
| TRT09 súmula 1, TRT12 IRDR 1, TRT07 IAC 1 | JSON do Pangea guardado, lido de novo | contido |

## Pendências

- **Súmulas do TRT6:** aguardando o Pangea.
- **Conferência com as páginas oficiais:** os TRTs 8, 9, 12 e 18 têm páginas de súmulas que poderiam conferir o Pangea, como foi feito no TRT4 e no TRT15. Fica para um passo próprio; a página oficial prevalece.

## Decisões tomadas sem o dono

1. **Pangea como fonte de todos os pares que ele cobre.** Repete a escolha do brief 016 para os TRTs 1, 2 e 3. A conferência com as páginas oficiais, que prevalecem, fica como pendência.
2. **Súmulas do TRT6 esperam o Pangea,** pela decisão 2(b) do dono. Não abri parada nova.
3. **Teses do TRT6 pela página oficial,** com a regra própria `trt6_teses_v1`, porque o Pangea não as tem.
4. **Lacunas registradas como `NAO_ENCONTRADO`:** teses prevalecentes dos TRTs 5, 6, 8, 10 e 12 (a do TRT6 foi coletada pela página) e IAC do TRT6. Nenhuma está no Pangea, e nenhuma página oficial foi encontrada.
