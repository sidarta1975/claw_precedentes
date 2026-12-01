# Execução do brief 018 — Onda 5: TRF6, TRF5, TRF2 e TRUs (parcial)

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Situação:** em execução. Só a fase 1 (levantamento) foi feita para os três TRFs; as TRUs não foram levantadas. Nenhum código ainda.

## Fase 1 — Levantamento até aqui

### Acesso

| Domínio | `robots.txt` |
|---|---|
| `portal.trf6.jus.br` | 200, sem proibições |
| `www.trf5.jus.br` | 200, padrão do Joomla |
| `www10.trf2.jus.br` | 200; o portal antigo redireciona para um aviso de "conteúdo legado", que só é acessível com login |
| `www.trf2.jus.br` (site novo) | 200, padrão do Drupal |

### Achados

| Tribunal | Tipo | Achado |
|---|---|---|
| TRF6 | IRDR e IAC | Tabela "IRDRs em tramitação" na página do NUGEPNAC. **Cada IRDR é identificado só pelo número do processo** (ex.: 1003201-08.2022.4.06.0000), sem numeração própria de tema. |
| TRF6 | súmulas | não achei página própria |
| TRF6 | TRU | página "Teses, Súmulas e Representativos" da Turma Regional de Uniformização e PDF "Enunciados Unificados das Turmas Recursais – JEF – 6ª Região"; não lidos ainda |
| TRF5 | IRDR e IAC | só "levantamentos" em PDF (`BaseLevantamento_de_quantitativo_de_IRDRs_2015_a_2026.PDF` e o de IAC), de 23/10/2026; a estrutura não foi lida ainda |
| TRF5 | súmulas | o link "Súmulas" do menu volta para a página de navegação "legislacao-home" |
| TRF2 | todos | a página do NUGEPNAC no site novo só traz a resolução de criação; listas não encontradas |

## Parada — TRF6 (`AGENTS` 7.1, item 5: contrato do identificador)

**O problema:**
- O TRF6 não numera seus IRDR.
- O padrão (item 2) diz "a numeração é a do tribunal".
- Sem número, o contrato pede `SN-<data de publicação>-<hash>`, e a tabela não traz data de publicação.

**Pergunta ao dono:** como identificar o IRDR do TRF6?
- (a) Usar o número do processo, só com dígitos, como `NUMERO` (ex.: `TRF6:IRDR:10032010820224060000`).
- (b) Usar `SN-` com a data de admissão, se for encontrada.
- (c) Esperar uma numeração oficial.

## Próximos passos

1. **TRF5:** ler os dois PDFs de levantamento e verificar se uma regra única (`pdf_pypdf_v1` mais regra própria) cobre todos os itens.
2. **TRF2:** procurar súmulas, IRDR e IAC no site novo.
3. **TRUs 1 a 6:** levantar nas páginas de cada TRF, incluindo a da TRU6 já achada.
