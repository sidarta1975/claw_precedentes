# Padrão de coleta por tribunal

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Vale para:** os briefs de onda do roteiro `docs/roteiro_tribunais_2026-12-01.md`

Este documento junta o que os briefs 006 a 012 fixaram. Os briefs de onda só dizem o que muda.

## 1. Sequência para cada tribunal

1. **Acesso.**
   - `robots.txt` de cada domínio pelo `ClienteHttp`; redirecionamento confere o `robots.txt` de cada salto.
   - Desafio anti-robô = `AcessoBloqueado`. Nunca trocar de identificador.
   - Em bloqueio, o tribunal (ou só o tipo bloqueado) fica `SEM_COLETA_AUTOMATICA` e o trabalho segue.
2. **Levantamento.** Encontrar no site oficial as páginas ou arquivos de cada tipo do brief. Registrar no relatório, por tipo:
   - endereço e formato;
   - total informado e maior número;
   - literais de situação;
   - três exemplos.
3. **Escolha da fonte.**
   - Ordem de preferência: estruturado → página → PDF/RTF.
   - Documento oficial público entregue sem desafio pode ser usado.
   - Compilação de terceiros nunca é fonte.
4. **Ficha do site.** Gravar na tabela `fonte`. Sites com a mesma estrutura técnica reaproveitam um módulo de apoio comum.
5. **Coleta.** Um módulo por tribunal e tipo, em `fontes/<tribunal>_<tipo>.py`, com `coletar` e `inspecionar` e o subcomando `coletar <tribunal>-<tipo> [--inspecionar]`.
6. **Certificação.**
   - primeira coleta real;
   - segunda coleta zerada;
   - três textos por tipo conferidos por um segundo método.
7. **Fechamento por tribunal**, para que um bloqueio ou uma parada num tribunal não segure os demais.

## 2. Espécies e identificadores

| O que a fonte chama | Espécie | Identificador |
|---|---|---|
| Súmula | `SUMULA` | `<TRIB>:SUMULA:<n>` |
| IRDR | `IRDR` | `<TRIB>:IRDR:<n>` |
| IAC | `IAC` | `<TRIB>:IAC:<n>` |
| Tese jurídica prevalecente (TRT) ou tese de uniformização regional | `TESE` | `<TRIB>:TESE:<n>` |
| Enunciado de turma recursal, de turma de uniformização ou de colégio recursal | `ENUNCIADO` | ver item 3 |
| Tema representativo da TNU | `TEMA_REPETITIVO` | `TNU:TEMA_REPETITIVO:<n>` |

A numeração é a do tribunal. O número do processo vai para `campos_fonte_json`.

## 3. Enunciados de turmas: decisão pendente do dono

Turmas recursais costumam ter numeração própria por órgão (cível, criminal, fazenda pública, uniformização). Hoje a espécie `ENUNCIADO` não numera por órgão. Para coletá-los, seria preciso mudar `especie.json` e o contrato do identificador para a versão 1.1.

**Isso é decisão do dono (parada obrigatória 5).** Até a decisão, os briefs coletam súmulas, IRDR, IAC e teses. Os enunciados de turma ficam `parado: contrato do identificador para ENUNCIADO por órgão`.

## 4. Texto, situação e saltos

- **Texto:**
  - pelas regras aprovadas (`html_v1`, `pdf_pypdf_v1`, `rtf_v1`), com corte só das pontas e retirada da marca de situação idêntica à da lista;
  - itens (I, II...) ficam no texto;
  - notas de redação, histórico, publicação e referências vão para `campos_fonte_json`.
- **IRDR, IAC e temas:** tese firmada (`TESE`); sem tese, a questão submetida (`QUESTAO`).
- **Situação:** literal da fonte, convertido por `conversao_situacao.json`, com prefixos quando a fonte usar texto livre. Conversões já aprovadas pelo dono nos briefs anteriores, para manter coerência entre tribunais:

  | Literais | Conversão |
  |---|---|
  | em vigor, mantida, inserida, atualizada, republicada | `vigente` |
  | alterada, nova redação, cancelado um item | `alterado` |
  | revisada | `revisado` |
  | cancelada, revogada | `cancelado` |
  | cancelada por conversão, aglutinação, incorporação ou nova redação de outro enunciado; superada | `superado` |
  | afetado, admitido, em julgamento, pendente | `afetado` |
  | sobrestado, suspensão deferida | `suspenso` |
  | inadmitido, prejudicado, sem processo vinculado | sem conversão |

  Literal fora da tabela fica sem conversão e vai para o relatório.
- **Saltos:** pela função comum de `registro.py`, por tribunal, espécie e órgão.

## 5. Conversão para o pandora_96

- **Com nível existente na escala:**
  - súmula da TNU → `9_Sumula_TNU`;
  - súmula de TRU → `10_Sumula_TRU`;
  - IRDR e IAC de TJ, TRF, TRT e TJM → `5_IRDR_*` e `5_IAC_*`.
- **Sem nível:** súmula de TJ, TRF, TRT, TRE e TJM; tese de TRT; tema da TNU. Ficam com `precedent_hierarchy` nulo e motivo "nível inexistente na escala do pandora_96".
- **Criar nível novo é parada.**

## 6. Nível de certificação

- **`CERTIFICADO_COM_RESSALVAS`:** os testes passam, sem conferência no Pangea/BNP.
- **`PARCIAL`:** parte do acervo inacessível ou fonte antiga.
- **`SEM_COLETA_AUTOMATICA`:** bloqueio.
