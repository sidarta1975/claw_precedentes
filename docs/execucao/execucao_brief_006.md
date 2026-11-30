# Execução do brief 006 — primeira fatia: temas do STJ

Data: 2026-11-29. Resultado: GATE VERDE (130 testes), só com arquivos de exemplo, sem rede.

## O que foi feito

- `coleta/http.py`: identificação `claw_precedentes/0.1.0 (+contato)`, `robots.txt`
  lido uma vez por domínio, intervalo aleatório entre acessos ao mesmo domínio, uma
  conexão por domínio, novas tentativas com espera 1, 2 e 4 s (ou `Retry-After`, se
  maior) em erro 5xx ou de rede; `AcessoProibido` e `FalhaDeAcesso`.
- `coleta/captura.py`: bytes originais em `dados/capturas/<fonte>/<AAAAMMDD-HHMMSS>_<sha12>.<ext>`;
  mesmo SHA-256 não grava o arquivo de novo, mas registra a linha em `captura`.
- `padronizacao.py`: igual a `normalize_text` e `compute_main_text_hash` do pandora_96
  (mesmos casos de teste).
- `registro.py`: `registrar_versao` com as regras do brief; TXT gravado byte a byte
  igual ao campo do CSV.
- `execucao.py`: `iniciar`, `ponto`, `concluir`, `falhar` em `execucao_evento`.
- `fontes/stj_precedentes_qualificados.py`: `package_show` → `Temas.csv` → leitura com
  `;` → espécie por `tipoPrecedente` → identificador → texto (`teseFirmada`, senão
  `questaoSubmetidaAJulgamento`) → registro. `inspecionar` compara os `Temas.csv`
  disponíveis sem gravar no banco.
- CLI: `coletar stj-precedentes-qualificados [--recurso ID] [--inspecionar]`. No fim
  mostra as contagens e grava `dados/relatorios/coleta_<execução>.json` com recurso
  usado, codificação, valores distintos de `tipoPrecedente` e `situacao` e linhas com erro.

## Aceites cobertos por teste

- Amostra sintética: 6 enunciados, 6 versões, 6 eventos `COLETA`; segunda coleta não
  grava enunciado, versão nem evento.
- Uma vírgula a menos na tese gera 1 versão e 1 `NOVA_VERSAO_TEXTO`.
- Só a situação mudando gera 1 `MUDANCA_SITUACAO` e nenhuma versão.
- TXT byte a byte igual ao campo (inclusive quebra de linha `\r\n` dentro da tese).
- Padronização igual à do pandora_96 (BOM, CRLF, controle, NFC).

## Decisões tomadas na execução

- **Qual `Temas.csv`:** o de `last_modified` mais recente; os outros ficam listados no
  relatório. `--recurso` força outro; `--inspecionar` mostra as diferenças.
- **Codificação:** UTF-8 (com ou sem BOM) primeiro, depois cp1252; a usada vai no
  relatório e em `campos_fonte_json` (`_codificacao`).
- **`tipoPrecedente`:** como os valores reais ainda não foram vistos, a tabela aceita
  variações comuns (`Tema`, `Tema repetitivo`, `RR`, `IAC`, `SIRDR`, `Controvérsia`,
  `PUIL`). Valor fora dela vira `QUEBRA_COLETA` e aparece no relatório — nada é adivinhado.
- **Mesmo identificador duas vezes no arquivo:** a segunda linha vira evento
  `DUPLICIDADE` e não é gravada.
- **Tabela de situação do STJ:** continua vazia; toda situação fica com conversão nula
  até a primeira coleta real mostrar os valores.

## Pendente (só no Mac, com ordem do dono)

A máquina usada nesta execução não acessa o site do STJ. Aceites 6 e 7 (coleta real e
segunda coleta sem gravação) ficam para o dono rodar no Mac.
