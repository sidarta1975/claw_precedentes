# Execução do brief 030 — Execução periódica das coletas

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7). Executado antes do brief 018 por decisão do dono (fila reordenada).

**Resultado:**
- **`coletar todas`:** roda as 48 coletas (28 fontes e 20 pares do Pangea) em sequência, cada uma isolada, e grava o resumo em `dados/relatorios/`.
- **Rodada real:** **1h04min (3.848,6 s), 48 fontes, nenhuma falha, nenhum evento novo.**
- **Coleta semanal:** `scripts/coleta_semanal.sh` chama a coleta, a cópia (se houver destino) e a situação. O modelo de LaunchAgent roda aos domingos às 3h.
- **Instalação:** é do dono. Os comandos estão no fim deste relatório.
- **Gate:** verde.

## Fase 1 — Proposta

**Comando `coletar todas` (`cli.py`):**

```python
ORDEM_TODAS: tuple[str, ...]          # fontes na ordem do roteiro; "pangea:<órgão>:<espécie>" para o Pangea
FORA_DE_TODAS: dict[str, str]         # fonte -> motivo de ficar fora
def _coletar_todas(args) -> int       # chama main(...) por fonte; captura Exception e SystemExit
```

O resumo vai para `dados/relatorios/coletar_todas_AAAAMMDD-HHMMSS.json` e tem:
- `inicio` e `fim`;
- `segundos_total`;
- `fora`;
- `fontes`, com fonte, código, segundos e erro de cada uma.

**Arquivos novos:**
- `scripts/coleta_semanal.sh`;
- `config/launchd/com.claw_precedentes.coleta.plist.exemplo`, com os marcadores `__PROJETO__` e `__UV_DIR__`, para domingo às 3h e log em `dados/logs/coleta_semanal.log`.

**Casos de borda:**
- fonte que levanta exceção ou `SystemExit`;
- fonte pulada por bloqueio (código 3) ou por coleta suspensa (brief 027);
- destino da cópia não configurado;
- computador em repouso ou desligado no horário.

## Fase 2 — Crítica

- **Ordem.** Segue o roteiro: tribunais superiores, TNU, TJSP, TRF4, TRTs (página oficial e depois o Pangea), TJRJ, TJMG, TJRS e TJPR.
- **Intervalos.** Vêm do próprio `ClienteHttp` de cada fonte (o maior entre a configuração e o `Crawl-Delay`). Nada novo foi preciso.
- **Fora da rodada:** os repetitivos do TST, por decisão do dono. A nova tentativa é única e fica no brief 026.
- **Sem paralelismo.** As coletas rodam uma de cada vez. Coletas simultâneas no mesmo banco já falharam antes (banco bloqueado).
- **Primeiro defeito**, achado na revisão: o campo `inicio` do resumo registrava a hora do fim. Corrigido, e o resumo agora tem `inicio` e `fim`.
- **Segundo defeito:** o comentário do modelo do LaunchAgent dizia que a coleta roda depois se o computador estiver desligado. O `launchd` só faz isso quando o computador estava **em repouso**. Corrigido.

## Fase 3 — Implementação

| Arquivo | Situação |
|---|---|
| `src/claw_precedentes/cli.py` | subcomando `coletar todas`, `ORDEM_TODAS`, `FORA_DE_TODAS` e resumo JSON |
| `scripts/coleta_semanal.sh` | novo, executável |
| `config/launchd/com.claw_precedentes.coleta.plist.exemplo` | novo; `plutil -lint` OK |
| `tests/test_cli.py` | testes de isolamento de falhas e do modelo do LaunchAgent |

## Fase 4 — Testes

| Teste | O que prova |
|---|---|
| `test_coletar_todas_isola_falhas` | uma fonte simulada que levanta exceção e outra que sai com `SystemExit` não interrompem as demais; todas aparecem no resumo |
| `test_modelo_launchd_sem_caminho_absoluto` | o modelo é um plist válido, roda no domingo às 3h, usa só os marcadores e o script chama `coletar todas` e `copia-seguranca` |

## Fase 5 — Certificação

**Gate:** verde (329 testes), rodado de novo no fechamento.

**`coletar todas` real**, rodado sozinho em 2026-12-01, das 17h23 às 18h27. Resumo em `dados/relatorios/coletar_todas_20261201-182727.json`.

```
fontes: 48; com falha ou puladas: 0
tempo total: 3848.6 s
```

| Fonte mais demorada | Segundos | Por quê |
|---|---|---|
| súmulas do STF | 2.679,8 | uma página por súmula (736) com o intervalo do domínio |
| súmulas da TNU | 318,6 | uma página por súmula (89) |
| súmulas vinculantes do STF | 226,9 | uma página por súmula (63) |
| IRDR do TJSP | 223,3 | uma página por tema (64) |
| temas da TNU | 47,0 | — |

- **Eventos:** o maior id continuou 10.773. Foi a terceira rodada seguida sem nenhum evento novo, e a memória dos sites (brief 027) também não acusou nada.
- **Desta vez:** nenhuma fonte foi pulada, e o TJRJ e o Pangea responderam.

**Lista de verificação do brief:**
1. Gate verde: sim.
2. `coletar todas` real uma vez, com o tempo total: sim, 3.848,6 s (1h04min).
3. Uma fonte simulada com falha não interrompe as demais: sim (`test_coletar_todas_isola_falhas`).

## Como instalar a coleta semanal (dono)

A instalação fica com você porque muda o seu computador (`AGENTS`, seção 2). São três passos no Terminal, dentro da pasta do projeto.

**1. Criar a pasta de log e o LaunchAgent a partir do modelo.**

Este comando troca os marcadores pela pasta do projeto e pela pasta onde está o `uv`. O arquivo pronto vai para `~/Library/LaunchAgents`.

```
mkdir -p dados/logs
sed -e "s|__PROJETO__|$(pwd)|g" -e "s|__UV_DIR__|$(dirname "$(command -v uv)")|g" config/launchd/com.claw_precedentes.coleta.plist.exemplo > ~/Library/LaunchAgents/com.claw_precedentes.coleta.plist
```

**2. Ligar o agendamento.** A partir daí, a coleta roda todo domingo às 3h.

```
launchctl load ~/Library/LaunchAgents/com.claw_precedentes.coleta.plist
```

**3. (Opcional) Testar agora, sem esperar o domingo.** Leva cerca de uma hora. O andamento aparece em `dados/logs/coleta_semanal.log`.

```
launchctl start com.claw_precedentes.coleta
```

**Para desligar:**

```
launchctl unload ~/Library/LaunchAgents/com.claw_precedentes.coleta.plist
```

**Avisos:**
- Se o Mac estiver em repouso às 3h de domingo, a coleta roda quando ele acordar. Se estiver desligado, a coleta daquela semana não roda.
- Não rode outra coleta manual enquanto a semanal estiver rodando, porque as duas usariam o mesmo banco ao mesmo tempo.
- A cópia de segurança só entra na rodada depois que `destino_copia` for definido no `config/config.toml` (pendência do brief 028).

## Pendências

- Instalação do LaunchAgent: dono.
- `destino_copia`: dono (brief 028).

## Decisões tomadas sem o dono

1. **Os repetitivos do TST ficam fora do `coletar todas`** (`FORA_DE_TODAS`), conforme a decisão do dono de fazer só a nova tentativa única do brief 026. O motivo aparece no resumo de cada rodada.
2. **O código de saída do `coletar todas` é sempre 0** quando a rodada termina. Uma fonte pulada por bloqueio é situação prevista, e não falha do agendamento. As falhas ficam no resumo JSON e no `situacao`.
3. **O `coleta_semanal.sh` devolve o código da cópia** quando ela falha, para o erro aparecer no log do `launchd`.
4. **O comando `situacao` roda no fim do script,** e só a saída JSON é guardada. Assim o retrato fica em `dados/relatorios/` a cada semana.
5. **Domingo às 3h, como o brief pede.** Uma rodada dura cerca de uma hora, quase toda nas páginas do STF por causa do intervalo do domínio.
