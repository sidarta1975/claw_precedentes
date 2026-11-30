# Execução — correção do brief 006: coleta do STJ sem `/api/`

Data: 2026-11-30. Resultado: **GATE VERDE (155 testes)**, só com arquivos de exemplo e sem
rede. Coleta real feita: a primeira gravou 2.363 enunciados e a segunda, **0 enunciados novos
e 0 versões novas**.

## Motivo da correção

As duas coletas reais de 2026-11-30 às 16:45 terminaram em `ERRO` com
`AcessoProibido('https://dadosabertos.web.stj.jus.br/api/3/action/package_show?…')`.
O `robots.txt` do portal (lido em 2026-11-30):

```
User-agent: *
Disallow: /dataset/rate/
Disallow: /revision/
Disallow: /dataset/*/history
Disallow: /api/
Crawl-Delay: 10
```

## O que foi feito

### `fontes/stj_precedentes_qualificados.py`

- **Fim do `package_show`.** O código lê a página HTML do conjunto
  (`/dataset/precedentes-qualificados`) com `html.parser`. Cada `li.resource-item` dá o id,
  o nome (`title` do `a.heading`), a página do recurso e o endereço de download (link com
  `/resource/<id>/download/`).
- **Candidatos.** Só recursos com nome exatamente `Temas.csv`. O filtro antigo aceitava
  "temas" em qualquer parte do nome e teria pegado `dicionario-temas.csv`.
- **Data de atualização.** Vem da página de cada `Temas.csv`, na linha "Dados atualizados
  pela última vez" ("30 de novembro de 2026"). A tabela de meses fica como constante no
  módulo (risco 6, aceito).
- **Escolha do recurso.** Vale `--recurso`; sem ele, o único candidato ou o de data mais
  recente. Com mais de um candidato, empate ou data ausente levantam `FonteInvalida`
  pedindo `--recurso`, sem desempate adivinhado.
- **Separador pelo cabeçalho.** O código tenta `,` e depois `;`, e usa o primeiro que dá um
  cabeçalho com `sequencialPrecedente`, `tipoPrecedente` e `numeroPrecedente`. Se nenhum
  der, levanta `FonteInvalida` sem gravar enunciado nem evento. O separador usado vai no
  relatório (`separador`), no log e em `campos_fonte_json` (`_separador`), junto com
  `_codificacao`.
- **Evento `DUPLICIDADE`.** Guarda a linha descartada inteira em `campos` (nomes e valores
  exatos do CSV), o número dela em `linha` e o da linha gravada em `linha_mantida`.
- **Número de linha.** É a linha física do arquivo onde o registro **começa**. Antes era
  onde terminava, o que diverge quando a tese tem quebra de linha.
- **Capturas.** A página do conjunto e as páginas de recurso são guardadas pela captura.
- **Erros de acesso.** Resposta 4xx vira `FalhaDeAcesso`. O erro em `execucao_evento` fica
  `fonte pulada: AcessoProibido: <url>` ou `fonte pulada: FalhaDeAcesso: <url>`.
- **Tabela `fonte`.** Ganha linha nova, só por acréscimo, quando `enderecos_json` muda. No
  banco do Mac: linha 1 com o `package_show` e linha 2 com a página do conjunto.
- **`--inspecionar`.** Traz a data literal e a convertida, o SHA-256, o separador e o
  recurso que seria escolhido (ou o motivo de não escolher).

### Outros arquivos

- **`coleta/http.py`:** o intervalo entre acessos ao mesmo domínio é o maior entre o
  sorteado na configuração e o `Crawl-Delay` do `robots.txt`. Na coleta real, os acessos
  saíram a cada ~10 s.
- **`cli.py`:** `AcessoProibido` e `FalhaDeAcesso` viram uma linha em português na saída de
  erro, sem traceback, com código de saída 2.
- **`config/config.toml`:** criado a partir do exemplo, com o contato do dono. Está no
  `.gitignore` (linha `config/config.toml`).

## Testes

- **Fixtures sintéticas:** `tests/fixtures/stj/conjunto.html` (6 recursos, dois
  `Temas.csv`), `recurso_novo.html` e `recurso_antigo.html`. A `package_show.json` foi
  removida.
- **Página e escolha:** leitura da página do conjunto; página sem recursos; data da página
  de recurso; conversão de datas (inclusive formato desconhecido e data impossível);
  escolha (empate, data ausente, sem download, `--recurso`); empate na coleta não grava
  nada.
- **Acesso:** `robots.txt` proibindo gera `ERRO` "fonte pulada"; 404 vira `FalhaDeAcesso`;
  nenhum acesso a `/api/`; linha nova em `fonte`.
- **Separador:** CSV com vírgula coletado por inteiro, com `_separador` e `_codificacao`
  gravados; detecção de `,` e de `;`; tabulação, cabeçalho sem os campos obrigatórios e
  arquivo vazio dão `FonteInvalida`; cabeçalho errado não grava nada.
- **`DUPLICIDADE`:** o evento guarda os 21 campos da linha descartada e os números das
  duas linhas.
- **Crawl-Delay:** maior e menor que a configuração.
- **CLI:** código 2, uma linha, sem traceback.

```
155 passed in 0.99s
GATE VERDE
```

## Fase 5 — coleta real (2026-11-30)

Os três comandos rodaram na ordem pedida. Todos saíram com código 0.

### 1. `--inspecionar`

| Recurso `Temas.csv` | Dados atualizados | Bytes | SHA-256 | Separador | Linhas | Quebradas |
|---|---|---|---|---|---|---|
| `df29da13-7d6b-41ba-ad96-cd1a5bbd191c` (escolhido) | 30 de novembro de 2026 | 2.635.489 | `bc3a084a402f…` | `,` | 2.425 | 0 |
| `764de222-f27b-4f1f-a1c6-53be1e91729c` | 13 de novembro de 2026 | 2.661.062 | `54a3145f8cb7…` | `,` | 2.416 | 0 |

- **Codificação:** utf-8-sig nos dois.
- **Cabeçalho:** 22 colunas. Uma a mais que o dicionário do brief 006:
  `dataPublicacaoAcordao`, que vai para `campos_fonte_json`.

### 2. Primeira coleta (execução `20261130-171258-436c90b6`)

| Contagem | Valor |
|---|---|
| linhas lidas | 2.425 |
| enunciados novos | 2.363 |
| versões novas | 2.363 |
| mudanças de situação | 0 |
| linhas com erro | 62 (20 `QUEBRA_COLETA` + 42 `DUPLICIDADE`) |

- **Espécies gravadas:** `TEMA_REPETITIVO` 1.473, `CONTROVERSIA` 830, `PUIL` 27, `IAC` 22,
  `SIRDR` 11.
- **Tipo de texto:** `TESE` 1.198 e `QUESTAO` 1.165.
- **Metadados:** as 2.363 versões têm `_separador = ","` e `_codificacao = "utf-8-sig"`.
- **`QUEBRA_COLETA`:** as 20 linhas com `tipoPrecedente` vazio, como decidido. Três delas
  são o grupo "vazio 1475" da tabela de duplicidades, por isso viram `QUEBRA_COLETA` e não
  `DUPLICIDADE`.
- **`DUPLICIDADE`:** 42, que são as 44 repetições menos as 2 do grupo vazio.

### 3. Segunda coleta (execução `20261130-171339-a8809734`)

| Contagem | Valor |
|---|---|
| linhas lidas | 2.425 |
| enunciados novos | **0** |
| versões novas | **0** |
| mudanças de situação | 0 |
| linhas com erro | 62 |

O banco segue com 2.363 enunciados e 2.363 versões.

**Ponto de atenção:** a segunda execução gravou de novo os 62 eventos de erro (20
`QUEBRA_COLETA` + 42 `DUPLICIDADE`), agora ligados ao novo `execucao_id`. Enunciados e
versões não se repetem, mas os eventos de linha rejeitada se acumulam a cada execução. Não
mexi no registro (fora do escopo). Ver pendência 1.

### Valores distintos de `tipoPrecedente`

| `tipoPrecedente` | Linhas |
|---|---|
| Tema | 1.507 |
| Controvérsia | 837 |
| PUIL | 27 |
| IAC | 23 |
| (vazio) | 20 |
| SIRDR | 11 |

### Valores distintos de `situacao` (26 valores, 2.425 linhas)

| `situacao` | Linhas |
|---|---|
| Trânsito em Julgado | 1.086 |
| Vinculada a Tema | 473 |
| Cancelada | 337 |
| Cancelado | 202 |
| Afetado | 90 |
| Acórdão Publicado | 68 |
| Acórdão Publicado - RE Pendente | 45 |
| Em Julgamento | 25 |
| Pendente | 17 |
| Revisado | 16 |
| Relevância reconhecida | 15 |
| Sobrestado | 14 |
| Sem processo vinculado | 8 |
| Mérito Julgado | 7 |
| Suspensão indeferida | 5 |
| Sem Processo Vinculado | 3 |
| Admitido | 2 |
| Prejudicada | 2 |
| Relevância reconhecida com reafirmação de jurisprudência | 2 |
| Vinculada a tema repetitivo | 2 |
| Afetado - Possível Revisão de Tese | 1 |
| Em Afetação | 1 |
| Finalizada determinação de suspensão | 1 |
| Não cabimento do recurso especial, com fixação de tese negativa | 1 |
| Sobrestada | 1 |
| Suspensão deferida | 1 |

Há grafias diferentes para o mesmo sentido aparente (Cancelada/Cancelado, Sem processo
vinculado/Sem Processo Vinculado, Sobrestado/Sobrestada). A tabela de conversão deve ter
uma entrada por literal, sem unificar por inferência.

## Os 38 pares `tipoPrecedente` + `numeroPrecedente` repetidos

Analisados **antes** das coletas, na cópia local do `Temas.csv` escolhido (SHA-256
`bc3a084a…f34e9`, idêntico ao coletado), com o leitor do próprio projeto. As linhas são as
físicas onde o registro começa, as mesmas dos eventos.

| Classe | Repetições |
|---|---|
| idênticas | 0 |
| diferem só na situação | 0 |
| diferem no texto (`teseFirmada` / `questaoSubmetidaAJulgamento`) | **0** |
| diferem em outros campos | 44 |

- **O que difere:** nas 44 repetições (38 grupos), só `numeroRepercussaoGeralSTF` e
  `descricaoRepercussaoGeral`. O `sequencialPrecedente` é o mesmo dentro de cada grupo.
- **Leitura:** o arquivo tem uma linha por vínculo entre o tema do STJ e um tema de
  repercussão geral do STF. Exemplo: Tema 1426 aparece 4 vezes, com os temas do STF 810,
  1170, 1360 e 1361.
- **O que acontece na coleta:** a versão gravada traz em `campos_fonte_json` só o
  primeiro vínculo. Os demais ficam inteiros nos eventos `DUPLICIDADE`.

| tipoPrecedente | número | linha mantida | linhas descartadas | campos que diferem |
|---|---|---|---|---|
| (vazio) | 1475 | 4 | 6, 8 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Controvérsia | 75 | 156 | 157, 158 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Controvérsia | 92 | 175 | 176 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Controvérsia | 391 | 495 | 496 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Controvérsia | 569 | 785 | 786 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Controvérsia | 674 | 891 | 892 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Controvérsia | 748 | 966 | 967 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| IAC | 14 | 1063 | 1064 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 18 | 1153 | 1157 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 48 | 1218 | 1219 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 79 | 1267 | 1268 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 106 | 1312 | 1313 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 185 | 1535 | 1540 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 291 | 1766 | 1769 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 292 | 1772 | 1773 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 351 | 1922 | 1923 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 363 | 1947 | 1948 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 433 | 2086 | 2095 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 470 | 2230 | 2234 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 478 | 2263 | 2264 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 491 | 2320 | 2328 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 492 | 2336 | 2345 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 737 | 3327 | 3328 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 739 | 3330 | 3331, 3332 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 905 | 3950 | 3951, 3952 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 948 | 4146 | 4147 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 963 | 4174 | 4175 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1008 | 4228 | 4229 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1011 | 4232 | 4233 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1020 | 4251 | 4252 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1033 | 4265 | 4266 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1174 | 4447 | 4448 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1225 | 4507 | 4508 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1276 | 4558 | 4559 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1364 | 4647 | 4648 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1402 | 4686 | 4687 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1419 | 4704 | 4705 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |
| Tema | 1426 | 4712 | 4713, 4714, 4715 | descricaoRepercussaoGeral, numeroRepercussaoGeralSTF |

## Pendências

1. **Eventos de linha rejeitada a cada execução.** `QUEBRA_COLETA` e `DUPLICIDADE` são
   gravados de novo em toda coleta, hoje 62 por execução. É preciso decidir se isso conta
   como duplicação (regra 6) ou como diário da execução. Se contar, um brief futuro faz
   `registro.py` gravar o evento só quando o conteúdo mudar.
2. **Vínculos com a repercussão geral do STF.** Hoje esses vínculos ficam no primeiro
   registro e nos eventos `DUPLICIDADE`. Se interessarem como dado, um brief próprio pode
   gravá-los como relação, nos moldes do `Processos.csv`.
3. **Tabela de situação do STJ** em `conversao_situacao.json`: os 26 literais acima são a
   base. Todos estão com conversão nula até lá.
4. **Escolha entre os dois `Temas.csv`.** Pela data, `df29da13…` (30/11) prevalece sobre
   `764de222…` (13/11). Os dois têm o mesmo cabeçalho; o mais antigo tem 9 linhas a menos.
5. **Wildcard do `robots.txt`** (`/dataset/*/history`). O `RobotFileParser` não entende
   `*` e considera o endereço liberado. O código não acessa `history` (risco 4, aceito).
6. **`ESTADO_ATUAL` e `CONTEXT`** precisam registrar a primeira coleta real e o separador
   real (`,`). Cabe ao Claude App.

## Fechamento

O diretório ainda não é um repositório git (`git init` é do dono). Depois do `git init`, os
comandos de fechamento são, primeiro o código e depois os documentos:

```
scripts/fechar_tarefa.sh 006 src/claw_precedentes/fontes/stj_precedentes_qualificados.py src/claw_precedentes/coleta/http.py src/claw_precedentes/cli.py tests/fontes/test_stj_precedentes_qualificados.py tests/coleta/test_http.py tests/test_cli.py tests/fixtures/stj/conjunto.html tests/fixtures/stj/recurso_novo.html tests/fixtures/stj/recurso_antigo.html
```

```
scripts/fechar_tarefa.sh --documentos 006 docs/execucao/execucao_brief_006_correcao_robots.md
```
