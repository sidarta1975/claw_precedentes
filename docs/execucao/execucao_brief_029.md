# Execução do brief 029 — Exportação canônica e para o pandora_96

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7).

**Resultado:**
- **Contrato canônico 1.0:** escrito em `docs/contrato_exportacao_v1.md`.
- **Comandos novos:** `exportar canonico` e `exportar pandora-96`, que só leem o banco e registram em `entrega`.
- **Exportações reais:** geradas.
- **Parada específica do brief:** 868 enunciados do STJ (controvérsias, PUIL e SIRDR) não têm `legal_case_type`. O `pandora_96` os recusaria, e ficaram fora da exportação para ele. A pergunta está abaixo.
- **Gate:** verde.

## Fase 1 — Proposta

```python
CONTRATO_VERSAO = "1.0"
def linhas_canonicas(conexao, pasta_dados) -> Iterator[dict[str, Any]]
def exportar_canonico(conexao, pasta_dados, agora=None) -> Resultado
def exportar_pandora(conexao, pasta_dados, agora=None) -> Resultado
def cabecalho_pandora(linha, versao) -> dict[str, Any]
class ExportacaoRecusada(RuntimeError)
```

**Leitura:** o plano (seções 7, 14 e anexo A) e o esquema `metadados_all.csv` do `pandora_96`. O esquema foi só lido; nada foi escrito no `pandora_96`.

## Fase 2 — Crítica

- **Vocabulários.** Todos os `court_name` do banco estão na lista fechada do `pandora_96`. Todos os `legal_case_type` e `precedent_hierarchy` produzidos pela tabela estão nas listas fechadas dele.
- **Lacuna de tipo de ato.** As espécies CONTROVERSIA, PUIL e SIRDR do STJ não têm `legal_case_type`. É a escolha registrada no brief 003, que aguarda o anexo B do plano. O `legal_case_type` é obrigatório e de lista fechada, e o `pandora_96` recusa o documento inteiro.
- **Lacuna de nível.** `precedent_hierarchy` também é obrigatório no esquema. O plano (anexo A) manda exportar sem ele e registrar a perda em `source_metadata`. Segui o plano; quem decide a importação é o brief do `pandora_96`.
- **`is_qualified_precedent`.** Fica fora do cabeçalho (nulo), porque a lista de vinculantes está vazia.
- **Versões com `REVISAO_HUMANA`.** Ficam fora do texto e do histórico; os 18 eventos continuam no manifesto. Isso cumpre o pedido registrado no CONTEXT desde a retomada das paradas.

## Fase 3 — Implementação

| Arquivo | Conteúdo |
|---|---|
| `src/claw_precedentes/exportacao.py` | exportações e registro em `entrega` |
| `src/claw_precedentes/cli.py` | subcomando `exportar canonico \| pandora-96` |
| `docs/contrato_exportacao_v1.md` | contrato canônico 1.0 e formato do `pandora_96` |
| `tests/test_exportacao.py` | 4 testes |
| `tests/fixtures/exportacao/exemplo_canonico.json` | exemplo do contrato, com dados inventados |

## Fase 4 — Testes

| Teste | O que prova |
|---|---|
| `test_canonico_ignora_versao_errada` | versão marcada como erro fica fora; sem texto vira perda `main_text`; CONTROVERSIA sai sem tipo |
| `test_exemplo_do_contrato_tem_as_mesmas_chaves` | código e exemplo do contrato têm as mesmas chaves |
| `test_exportar_canonico_registra_entrega` | arquivo e linha em `entrega`; o banco de versões não muda; não sobrescreve |
| `test_exportar_pandora` | cabeçalho YAML só com valores e sem `document_category` nem `document_id`; tese em `binding_thesis_text`; não exportados contados |

## Fase 5 — Certificação

**Exportação canônica** (`canonico_20261201-201038.jsonl`, 33 MB, 1,6 s):

| Medida | Valor |
|---|---|
| Enunciados | 10.444 |
| Com texto | 10.333 |
| Versões válidas | 10.333 |

| Perda por campo | Enunciados |
|---|---|
| `legal_case_type` | 868 |
| `main_text` | 111 |
| `precedent_hierarchy` | 4.160 |
| `precedent_status` | 1.735 |

**Exportação para o `pandora_96`** (`pandora_96_20261201-201039/`, 37 MB):

| Medida | Valor |
|---|---|
| Arquivos | 9.465 |
| Não exportados: STJ CONTROVERSIA, PUIL e SIRDR sem `legal_case_type` | 830, 27 e 11 |
| Não exportados: sem texto | 111 |

| Perda por campo | Enunciados exportados |
|---|---|
| `precedent_hierarchy` | 3.259 |
| `precedent_status` | 1.246 |

As duas exportações estão registradas em `entrega`.

## Parada — tipo de ato das espécies CONTROVERSIA, PUIL e SIRDR do STJ

**O problema:**
- O `pandora_96` exige `legal_case_type`, numa lista fechada.
- A tabela do brief 003 deixou essas três espécies sem tipo e sem nível, à espera do anexo B do plano.
- Sem tipo, os 868 documentos seriam recusados na importação.

**Pergunta ao dono:** qual `legal_case_type` usar para controvérsia, PUIL e SIRDR do STJ?
- (a) `tese` para os três, sem nível, como as teses de TRT e TRU.
- (b) Outro valor da lista: `acordao`, `decisao_monocratica`, `recurso_repetitivo` e outros.
- (c) Mantê-los fora da exportação para o `pandora_96`, só na canônica.

## Decisões tomadas sem o dono

1. **Um TXT por versão,** como no anexo A. Hoje cada enunciado tem uma versão válida, então 9.465 arquivos correspondem a 9.465 enunciados.
2. **Cabeçalho YAML com escalares JSON,** para não acrescentar dependência.
3. **Enunciado sem texto fica fora da exportação para o `pandora_96`,** porque o corpo seria vazio. Ele continua na canônica.
4. **`precedent_status` só na versão vigente.** As versões antigas não levam situação.
