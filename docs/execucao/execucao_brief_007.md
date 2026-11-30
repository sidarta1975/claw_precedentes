# Execução do brief 007 — súmulas do STJ

Data: 2026-11-30. Resultado: **encerrado na fase 1**. O site de súmulas do STJ bloqueia
acesso automático. Fonte classificada como **`SEM_COLETA_AUTOMATICA`**. Decisão do dono:
encerrar o brief aqui (opção 1 de 3).

## O que a fase 1 encontrou

Três acessos em 2026-11-30, com 5 s entre eles, identificados como
`claw_precedentes/0.1.0 (+contato do dono)`:

| Endereço | Resposta |
|---|---|
| `https://scon.stj.jus.br/robots.txt` | 404: o arquivo não existe |
| `https://scon.stj.jus.br/SCON/sumstj/` | **403**, página "Enable JavaScript and cookies to continue" |
| `https://scon.stj.jus.br/SCON/sumstj/toc.jsp` | **403**, com `server: cloudflare` e `cf-mitigated: challenge` |

O domínio inteiro de súmulas passa por um desafio anti-robô do Cloudflare, que exige
JavaScript e cookies. O robô não chega à listagem, então nenhuma página de súmula, total
informado ou HTML de enunciado pôde ser conferido.

## Por que parou

- O brief prevê parar quando o `robots.txt` proíbe. Aqui o arquivo não existe, mas o efeito
  do desafio é o mesmo.
- A regra 8 do `AGENTS` e a seção 12 do plano proíbem contornar bloqueio. Por isso não se
  tentou navegador, cookies, outro identificador, o PDF `VerbetesSTJ.pdf` nem outro
  domínio.
- Nada foi gravado no banco.

## Classificação da fonte

| Tribunal | Tipo | Nível | Motivo | Verificado em |
|---|---|---|---|---|
| STJ | `SUMULA` | `SEM_COLETA_AUTOMATICA` | desafio anti-robô (Cloudflare) em `scon.stj.jus.br/SCON/sumstj/` | 2026-11-30 |

## Código alterado

Não estava no escopo do brief. Foi oferecido junto com a opção 1 e aceito pelo dono.

- **`coleta/http.py`:** nova `AcessoBloqueado`, subclasse de `AcessoProibido`. Uma resposta
  com cabeçalho `cf-mitigated: challenge` levanta `AcessoBloqueado` na primeira tentativa,
  sem nova tentativa. Assim a execução fica como `ERRO` "fonte pulada: AcessoBloqueado". Um
  403 sem esse cabeçalho continua sendo devolvido como antes.
- **`cli.py`:** mensagem própria ("o site bloqueia acesso automático em …"), com código de
  saída 2.
- **Testes:**
  - desafio vira `AcessoBloqueado` com um único acesso;
  - 403 sem desafio não é bloqueio;
  - mensagem do CLI.

```
163 passed in 1.25s
GATE VERDE
```

## Pendências

1. **Súmulas do STJ sem fonte automática.** Os caminhos que não contornam o bloqueio
   dependem do dono:
   - pedir ao STJ a liberação do robô identificado ou a inclusão das súmulas no portal de
     dados abertos;
   - usar o Pangea/BNP do CNJ, quando a credencial chegar.
2. **`ESTADO_ATUAL` e `CONTEXT`:** cabe ao Claude App registrar o nível
   `SEM_COLETA_AUTOMATICA` e a próxima fonte.
3. **Arquivos do brief que não foram criados:** `fontes/stj_sumulas.py`, as fixtures, os
   testes, os literais em `conversao_situacao.json` e a função comum de evento sem
   repetição em `registro.py`. Este último pode entrar no próximo brief de fonte em página.

## Leitura complementar (2026-11-30, a pedido do dono)

Uma única leitura de cada endereço, sem cookies nem navegador, com 5 s entre os acessos e
o `robots.txt` de cada domínio conferido antes. Nada foi coletado: o conteúdo baixado foi
descartado e nada foi gravado no banco nem no repositório.

| Endereço | `robots.txt` do domínio | HTTP | Tipo de conteúdo | Bloqueio |
|---|---|---|---|---|
| `https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf` | 404 (não existe) | 200 | `application/pdf` | não: servido pelo Cloudflare, sem `cf-mitigated` |
| `https://www.stj.jus.br/publicacaoinstitucional/index.php/sumstj` | 200; não proíbe `/publicacaoinstitucional/` | 404 | não informado | não: sem `cf-mitigated`, sem página de desafio |

Leitura: o desafio anti-robô de `scon.stj.jus.br` vale para `/SCON/sumstj/`, mas não para o
PDF dos verbetes, que responde normalmente. O endereço em `www.stj.jus.br` não existe
(404).

O brief 007 veda o PDF como fonte do texto. Usá-lo, mesmo só para conferência ou como
fonte, exige decisão do dono e brief novo.
