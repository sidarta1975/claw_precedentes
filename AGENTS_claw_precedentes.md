# AGENTS_claw_precedentes.md — regras do projeto

**Versão:** 1.0 · **Data:** 2026-11-28
**Derivado de:** `~/github/referencias/LEIA-ME.md` (07/11/2026) e `~/github/referencias/metodologia/AGENTS_TEMPLATE.md` (v2.0.0). Em conflito entre os dois, vale o `LEIA-ME`.

Define como o Claude App e o Claude Code agem neste projeto. O produto está descrito em `docs/plano_claw_precedentes_v4_2026-11-28.md`. O estado do trabalho, em `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`.

## 1. Ordem de leitura de qualquer sessão

1. Este arquivo.
2. `ESTADO_ATUAL_claw_precedentes.md`.
3. `CONTEXT_claw_precedentes.md`.
4. O brief em execução, e só os documentos que ele mandar ler.

## 2. Papéis

- **Claude App:** planeja, escreve briefs e documentos, mantém `CONTEXT` e `ESTADO_ATUAL`. Não edita código.
- **Claude Code:** executa o brief, escreve código e testes, roda o gate uma vez no fim e, com o gate verde, fecha o brief rodando ele mesmo `scripts/fechar_tarefa.sh`. Nunca roda `git commit`, `merge`, `push`, `reset` ou `rebase` diretamente: um hook do projeto bloqueia (seção 8).
- **Dono (Sidarta):** decide só as paradas obrigatórias (seção 7) e o que estiver fora do repositório (segredos, remoto e credenciais, cópia de segurança, LaunchAgent). O resto o Claude Code decide dentro destas regras e registra no relatório.

## 3. Princípios

1. Modularidade, simplicidade e qualidade.
2. Dados tratados por inteiro. Leitura parcial de texto só com justificativa aprovada pelo dono e registrada no `CONTEXT`.
3. Software funcionando antes de profundidade: cada brief entrega a menor fatia que roda.

## 4. Regras que nunca mudam

1. O texto guardado é idêntico ao publicado pela fonte.
2. A IA nunca escreve nem altera texto jurídico.
3. Em operação, nenhum dado sai do computador.
4. Todo item tem origem rastreável: endereço, data e impressão digital do original e do texto.
5. O banco é só de acréscimo: nenhum `UPDATE`, nenhum `DELETE`.
6. Executar duas vezes não duplica dados.
7. A falha em uma fonte não interrompe as demais.
8. As regras de acesso de cada site são respeitadas (`robots.txt`, termos de uso, ritmo baixo, nunca contornar bloqueio). Em detalhe (brief 009):
   1. O que o `robots.txt` proíbe não se acessa.
   2. Desafio anti-robô (Cloudflare ou similar) torna o endereço `AcessoBloqueado`, sem nova tentativa. Não se contorna com navegador, cookies ou outro identificador; o cliente não reenvia cookies.
   3. Documento oficial público entregue sem desafio pode ser usado, uma leitura por coleta, mesmo que outra página do mesmo site esteja bloqueada.
   4. Ordem de preferência das fontes: dado estruturado oficial (CSV, XLSX ou JSON público) → página oficial → PDF oficial. A fonte de ordem inferior só entra quando a superior não existe ou está bloqueada, e o motivo da escolha fica no relatório.
9. Em divergência entre fontes, prevalece a página oficial do enunciado.
10. Todo texto é tratado por inteiro.
11. O banco não depende de nenhum consumidor.
12. Tipo de ato e hierarquia vêm da fonte por tabela fixa, nunca por inferência do texto.

Cada regra tem teste automatizado. Brief que contrarie uma regra para e reporta, não implementa.

## 5. Padrões técnicos

- Python 3.11 a 3.13, `uv`, `ruff`, `mypy` estrito, `pytest`.
- Gate: `./verificar.sh`, que só aprova quando imprime `GATE VERDE`. O Claude Code roda uma vez, no fim do brief, como `./verificar.sh 2>&1 | tail -5`, e só repete se falhar. Durante a escrita, só testes pontuais (`uv run pytest tests/test_<modulo>.py -q`).
- Configuração em TOML (`tomllib`, biblioteca padrão).
- `logging`, sem `print`, exceto na saída do comando de linha de comando.
- Código do `jurimetria_comum` é **copiado, nunca importado**, com o cabeçalho de origem e versão. A versão copiada fica em `src/claw_precedentes/comum/VERSOES_COPIADAS.toml`.
- Vocabulários ficam em arquivos, não em código (`src/claw_precedentes/vocabularios/`).
- Nenhum dado real, caminho absoluto de máquina ou segredo no repositório. Os testes usam dados sintéticos. Um teste de guarda garante isso.
- Dados (banco, originais, TXT) ficam em `dados/`, fora do git.
- IA local só pelo módulo de classificação, sempre com consulta ao `porteiro` antes de cada lote (`~/github/porteiro_local/docs/INTEGRACAO.md`). Os briefs 001 a 023 não usam IA.

## 6. Briefs

- Nome: `docs/briefs/brief_claw_precedentes_NNN_<assunto>_<AAAA-MM-DD>.md`. O número nunca é reaproveitado.
- Seções: Objetivo, Por que, Leitura obrigatória, Escopo, Fora do escopo, Especificação, Aceite, Execução em 5 fases, Recomendação de execução.
- O brief só cria ou altera os arquivos listados no Escopo. Arquivo fora da lista: parar e reportar.
- Se o brief não bate com o repositório (arquivo que não existe, dependência não prevista): parar e reportar, nunca seguir pela interpretação mais razoável.

## 7. Execução em 5 fases, modo automático

Os briefs são processados pela fila `docs/fila_briefs.md`, em ordem, sem esperar aprovação entre as fases.

1. **Proposta.** Assinaturas das funções públicas com tipos, arquivos que serão criados, casos de borda e o que foi conferido nas fontes. Fica escrita no relatório; não se espera aprovação.
2. **Crítica.** Conferir a proposta contra este arquivo, o plano, o roteiro (`docs/roteiro_tribunais_2026-12-01.md`), o padrão de coleta (`docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md`) e o brief. Corrigir o que estiver errado, ou declarar "Nenhum problema. Prosseguindo."
3. **Implementação.** Código completo, tipos, docstring de uma linha em toda função pública.
4. **Testes.** Testes sem rede e sem dado real. Rede só por arquivo de exemplo sintético em `tests/fixtures/`.
5. **Certificação.** Gate verde, coletas reais (primeira e segunda), lista de verificação do brief. Relatório em `docs/execucao/execucao_brief_NNN.md` com: arquivos criados, saída do gate, contagens, pendências e a seção **"Decisões tomadas sem o dono"**. Terminar rodando o fechamento (seção 8): primeiro o código, depois `--documentos`.

### 7.1 Paradas obrigatórias

O Claude Code só para e pergunta ao dono nestes casos:

1. o total lido diverge do total informado pela fonte;
2. duas fontes oficiais mostram textos diferentes para o mesmo enunciado (salvo diferença só de espaços);
3. o texto exigiria ajuste fora das regras de extração aprovadas (`html_v1`, `pdf_pypdf_v1`, `rtf_v1`, corte de pontas, retirada da marca de situação);
4. é preciso escolher nível na escala do `pandora_96` ou criar tipo de documento ou espécie;
5. é preciso alterar documento canônico (`AGENTS`, plano, roteiro, padrão de coleta, contrato do identificador) além do que o próprio brief autoriza.

Bloqueio de acesso **não** é parada: a fonte fica `SEM_COLETA_AUTOMATICA`, com a data e o motivo, e o trabalho segue.

Numa parada, o Claude Code registra a pergunta no relatório e na fila, fecha o que já estiver pronto (outros tribunais ou tipos do mesmo brief) e passa ao próximo brief da fila.

### 7.2 Fila

`docs/fila_briefs.md` lista os briefs em ordem, com situação `pendente`, `em execução`, `feito`, `parado: <pergunta>` ou `aguardando: <condição>`. O Claude Code atualiza a fila no fechamento de documentos de cada brief. Brief com `aguardando` só roda quando a condição estiver cumprida. O comando do dono é: `Processe a fila de briefs.`

## 8. Git

- **Scripts `.sh` do projeto são rodados pelo Claude Code**, sem pedir ao dono: `./verificar.sh` (gate) e `scripts/fechar_tarefa.sh` (fechamento). A permissão está em `.claude/settings.json`.
- **Commit, merge e push só pelo `scripts/fechar_tarefa.sh`.** O hook `.claude/hooks/bloquear_git_direto.sh` recusa qualquer comando com `git commit`, `git push`, `git merge`, `git reset` ou `git rebase` que não seja o próprio script.
- **Fechamento de cada brief**, nesta ordem: `scripts/fechar_tarefa.sh <numero> <arquivos de código>` e depois `scripts/fechar_tarefa.sh --documentos <numero> <arquivos .md>`. Se o script recusar por arquivo fora da lista, o Claude Code mostra a lista ao dono e não contorna.
- **Repositório ainda inexistente:** o Claude Code roda `git init` e `scripts/fechar_tarefa.sh --inicial`, que passa pelo gate e faz dois commits de base (código, depois documentos) com tudo o que o `.gitignore` não exclui.
- Remoto e credenciais são do dono. Sem remoto, o script faz o commit e avisa que não houve push.
- Documentos do desenvolvimento (este arquivo, `CONTEXT`, `ESTADO_ATUAL`, plano, briefs, relatórios de execução) são commitados, sempre em commit separado do código. Nenhuma pasta de documentos fica no `.gitignore`.
- Este último ponto conflita com o `AGENTS_TEMPLATE` e com o `CLAUDE.md` do `pandora_96`. O conflito foi levado ao mantenedor de `referencias`. Até ele decidir, vale o `LEIA-ME`.

## 9. Resposta

- Resposta primeiro, explicação depois, sem narrar o processo.
- Comandos e prompts sempre em bloco próprio, sem `#` de comentário, com a explicação antes do bloco.
- Nunca citar só o número de um brief: sempre dizer em palavras o que ele faz.
- O que ainda não existe é dito como "planejado, não existe".
