# Execução do brief 011 — súmulas do TSE

Data: 2026-11-30. Resultado: **encerrado na fase 1, sem código**. O `robots.txt` do TSE
responde 403, o que o cliente trata como proibição total do domínio. Fonte classificada como
**`SEM_COLETA_AUTOMATICA`**. Decisão do dono: encerrar como proposto, só com documentos.

## O que a fase 1 encontrou

Quatro pedidos em 2026-11-30, todos a `https://www.tse.jus.br/robots.txt` (horário de
Brasília):

| Hora | Meio | Identificador | Resposta |
|---|---|---|---|
| 20:50:19 | `curl` | `claw_precedentes` (nome curto, sem versão nem contato) | **403**, página "Access Denied" do Akamai |
| 20:50:27 | `ClienteHttp` (página de súmulas e PDF) | identificação do projeto | 403 → `AcessoProibido` antes da página e do PDF |
| 20:50:28 | `ClienteHttp` (endereço de teste do domínio) | identificação do projeto | 403 → `AcessoProibido` |
| 20:50:34 | `curl`, só cabeçalhos | identificação do projeto | **403**, `content-type: text/html` |

- A página `https://www.tse.jus.br/legislacao/codigo-eleitoral/sumulas/sumulas-do-tse` e o
  PDF `https://www.tse.jus.br/legislacao/arquivos/tse-sumulas-do-tse-em-pdf` **não foram
  pedidos**: o cliente parou no `robots.txt`.
- Nenhum conteúdo de súmula foi lido. Nada foi gravado no banco nem em `dados/`.
- Não se procurou outro domínio do TSE. Não há outra fonte oficial conhecida das súmulas, e
  procurar uma seria contornar o bloqueio.

Por isso não foi possível mostrar onde começam e terminam verbete, preâmbulo, assinaturas,
publicação e notas (NE), como o brief pede.

## Desvio: pedido com identificador diferente

O primeiro pedido (20:50:19) saiu pelo `curl` com o identificador curto `claw_precedentes`,
e não com a identificação completa do projeto (nome, versão e contato). Isso contraria a
regra 4.8.2 do `AGENTS`, que proíbe trocar de identificador. Foi um único pedido ao
`robots.txt`. Recebeu 403 e não mudou nada no resultado nem no que foi lido. Não se repete:
a exploração passa só pelo `ClienteHttp` ou pela identificação completa.

## Por que parou

- Regra 4.8.1 do `AGENTS`: o que o `robots.txt` proíbe não se acessa. Pelo cliente
  (brief 009), 401 ou 403 no `robots.txt` contam como proibição total.
- A página e o PDF estão no mesmo domínio. A regra 4.8.3 (documento oficial entregue sem
  desafio) não se aplica, porque o próprio `robots.txt` já proíbe o acesso.
- O brief manda: em caso de bloqueio, o tipo fica `SEM_COLETA_AUTOMATICA`.

## Classificação da fonte

| Tribunal | Tipo | Nível | Motivo | Verificado em |
|---|---|---|---|---|
| TSE | `SUMULA` | `SEM_COLETA_AUTOMATICA` | `robots.txt` responde 403 (Akamai Access Denied) em `www.tse.jus.br` | 2026-11-30 |

As súmulas do TSE seguem cobertas pelo Pangea/BNP, como prevê o plano.

## Arquivos

- Criado: `docs/execucao/execucao_brief_011.md` (este relatório).
- Código: nenhum. As entradas TSE em `conversao_especie.json` e a família `TSE` em
  `conversao_situacao.json` ficam para quando houver fonte.
- Gate: não rodado, porque não houve alteração de código. O último gate verde foi o do
  fechamento do brief 010 (246 testes).

## Pendências

1. **Releitura única do `robots.txt` do TSE em outro dia.** Fica junto com a nova tentativa
   única dos repetitivos do TST (brief 010), quando o dono decidir. Se o 403 continuar, a
   classificação fica como está.
2. **Fonte alternativa oficial.** Só entra se o dono indicar um endereço oficial cujo
   `robots.txt` permita o acesso.
