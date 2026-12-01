# Execução do brief 028 — Comando de situação e cópia de segurança

Data: 2026-12-01. Modo automático (`AGENTS`, seção 7). Executado antes do brief 018 por decisão do dono (fila reordenada).

**Resultado:**
- **`situacao`:** mostra, por tribunal e espécie, os totais, os itens sem texto, os saltos e o nível de certificação. Também lista as fontes com erro na última coleta, as suspensões e quebras pendentes e as fontes sem coleta automática. Grava um JSON em `dados/relatorios/` e só lê o banco.
- **`copia-seguranca`:** junta banco, capturas e textos num `.tar.gz` com manifesto. Sem `destino_copia` configurado, recusa e explica.
- **`restaurar-copia`:** restaura só em pasta nova e confere tudo.
- **Gate:** verde (329 testes).
- **Prova real:** cópia e restauração conferidas numa pasta temporária, fora do repositório. O teste com o destino definitivo fica `aguardando: destino_copia definido pelo dono`.

## Fase 1 — Proposta

**`src/claw_precedentes/situacao.py` (novo):**

```python
def abrir_leitura(banco: Path) -> sqlite3.Connection          # mode=ro
def situacao(conexao: sqlite3.Connection) -> dict[str, Any]
def resumo(dados: dict[str, Any]) -> list[str]
```

O dicionário devolvido tem:
- `por_tribunal`: enunciados, sem texto, saltos, fontes e nível;
- `por_fonte`: última coleta, resultado, erro, última concluída, suspensões pendentes e itens rejeitados;
- `sem_coleta`;
- `bloqueadas_na_ultima_coleta`;
- `quebras_pendentes`.

**`src/claw_precedentes/copia.py` (novo):**

```python
class CopiaRecusada(RuntimeError): ...
@dataclass(frozen=True)
class Conferencia: pasta, arquivos, integridade, contagens, problemas; ok: bool
def copiar(pasta_dados: Path, destino: Path | None, agora: datetime | None = None) -> Path
def restaurar(arquivo: Path, pasta: Path, pasta_dados: Path) -> Conferencia
```

**Outros arquivos:**
- `src/claw_precedentes/vocabularios/certificacao.json` (novo): nível padrão das fontes coletadas e lista das fontes sem coleta automática, com data e motivo;
- `config.py`: campo opcional `destino_copia`;
- `config/config_exemplo.toml`: a linha comentada;
- CLI: comandos `situacao`, `copia-seguranca` e `restaurar-copia <arquivo> <pasta>`.

**Casos de borda:**
- sem destino configurado;
- destino dentro de `dados/`;
- banco ausente;
- cópia com o mesmo nome;
- restauração em `dados/`, dentro dela ou acima dela;
- pasta de restauração não vazia;
- arquivo alterado ou fora do manifesto;
- contagens diferentes.

## Fase 2 — Crítica

- **Formato da cópia.** O `zstd` não existe na biblioteca padrão do Python 3.11 a 3.13 (só no 3.14), então o arquivo é `.tar.gz`, como o brief prevê.
- **Banco em uso.** A cópia usa a API de backup do SQLite, que dá um retrato consistente mesmo com o banco aberto.
- **Extração segura.** `extractall(filter="data")` recusa caminhos absolutos e `..`.
- **Nível de certificação.** Não criei nível novo, só usei os dois já decididos: `CERTIFICADO_COM_RESSALVAS` para o que é coletado e `SEM_COLETA_AUTOMATICA` para o resto.

Nenhum outro problema. Prosseguindo.

## Fase 3 — Implementação

| Arquivo | Situação |
|---|---|
| `src/claw_precedentes/situacao.py` | novo |
| `src/claw_precedentes/copia.py` | novo |
| `src/claw_precedentes/vocabularios/certificacao.json` | novo (versão 1.0) |
| `src/claw_precedentes/config.py` | `destino_copia: Path \| None`, relativo à raiz |
| `config/config_exemplo.toml` | `# destino_copia = "/caminho/da/pasta/de/copias"` |
| `src/claw_precedentes/cli.py` | `situacao`, `copia-seguranca` (saída 2 quando recusa) e `restaurar-copia` |
| `tests/test_copia_situacao.py` | 7 testes |

**A cópia leva:**
- `claw_precedentes.db`, copiado pela API de backup;
- `capturas/` e `textos/`;
- `manifesto.json`, com o sha256 de cada arquivo e as contagens das 7 tabelas.

**A restauração confere:**
- sha256 de cada arquivo;
- arquivos faltando;
- arquivos fora do manifesto;
- `PRAGMA integrity_check`;
- contagens.

## Fase 4 — Testes

| Teste | O que prova |
|---|---|
| `test_copia_recusa_sem_destino` | sem `destino_copia`, recusa com explicação |
| `test_copia_recusa_destino_dentro_dos_dados` | o destino não pode estar em `dados/` |
| `test_copia_e_restauracao_conferidas` | cópia e restauração em pasta temporária; manifesto, integridade e contagens iguais |
| `test_restauracao_detecta_arquivo_alterado` | uma impressão diferente aparece em `problemas` |
| `test_restauracao_nunca_sobre_dados` | recusa `dados/`, uma subpasta dela e a pasta acima |
| `test_situacao_so_le` | abre só para leitura; uma escrita falha |
| `test_config_destino_copia` | lê e resolve o caminho do `config.toml` |

## Fase 5 — Certificação

**Gate:**

```
329 passed in 3.64s
GATE VERDE
```

**`situacao` real** (2026-12-01, 17h22). O relatório foi para `dados/relatorios/situacao_20261201-172252.json`.

```
TRIBUNAL ESPECIE: enunciados (sem texto) saltos nivel
STF SUMULA: 736 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STF SUMULA_VINCULANTE: 63 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STF TEMA_RG: 1292 (0) saltos 163 CERTIFICADO_COM_RESSALVAS
STJ CONTROVERSIA: 830 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STJ IAC: 22 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STJ PUIL: 27 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STJ SIRDR: 11 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STJ SUMULA: 676 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STJ TEMA_REPETITIVO: 1473 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
STM SUMULA: 18 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TJMG SUMULA: 93 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TJPR IRDR: 61 (8) saltos 0 CERTIFICADO_COM_RESSALVAS
TJRJ IAC: 10 (0) saltos 1 CERTIFICADO_COM_RESSALVAS
TJRJ IRDR: 56 (1) saltos 2 CERTIFICADO_COM_RESSALVAS
TJRS IAC: 6 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TJRS IRDR: 38 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TJSP ENUNCIADO: 10 (3) saltos 0 CERTIFICADO_COM_RESSALVAS
TJSP IAC: 6 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TJSP IRDR: 64 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TJSP SUMULA: 165 (4) saltos 0 CERTIFICADO_COM_RESSALVAS
TNU ENUNCIADO: 59 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TNU SUMULA: 89 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TNU TEMA_REPETITIVO: 402 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRF4 IAC: 13 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRF4 IRDR: 38 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRF4 SUMULA: 136 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT01 IAC: 3 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT01 IRDR: 37 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT01 SUMULA: 69 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT01 TESE: 13 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT02 IAC: 10 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT02 IRDR: 46 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT02 SUMULA: 80 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT02 TESE: 25 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT03 IAC: 1 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT03 IRDR: 52 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT03 SUMULA: 73 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT03 TESE: 23 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT04 IAC: 4 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT04 IRDR: 42 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT04 SUMULA: 142 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT04 TESE: 9 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT15 IAC: 1 (0) saltos 1 CERTIFICADO_COM_RESSALVAS
TRT15 IRDR: 27 (0) saltos 1 CERTIFICADO_COM_RESSALVAS
TRT15 SUMULA: 146 (25) saltos 0 CERTIFICADO_COM_RESSALVAS
TRT15 TESE: 10 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TST OJ: 709 (67) saltos 0 CERTIFICADO_COM_RESSALVAS
TST PRECEDENTE_NORMATIVO: 120 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
TST SUMULA: 463 (0) saltos 0 CERTIFICADO_COM_RESSALVAS
fontes: 49; última coleta com erro: 1
  ERRO tst-repetitivos em 2026-11-30T22:56:48.695Z: FonteInvalida('esperada 1 tabela #tabelaProcessos, achadas 0')
sem coleta automática:
  STJ SUMULA (página oficial): SEM_COLETA_AUTOMATICA (2026-11-30, desafio anti-robô (Cloudflare); coletadas pelo PDF oficial)
  TST IRR, IAC, IRDR: SEM_COLETA_AUTOMATICA (2026-11-30, portal bloqueou após 37 pedidos; nova tentativa única no brief 026)
  TSE SUMULA: SEM_COLETA_AUTOMATICA (2026-11-30, robots.txt responde 403 (Akamai))
  STM TEMA_REPETITIVO: NAO_ENCONTRADO (2026-11-30, não encontrado em fonte permitida)
  TRF3 todos: SEM_COLETA_AUTOMATICA (2026-12-01, tempo esgotado no robots.txt e na página inicial)
  TRF1 todos: SEM_COLETA_AUTOMATICA (2026-12-01, robots.txt proíbe todos os robôs fora dos buscadores)
  TJRS SUMULA: SEM_COLETA_AUTOMATICA (2026-12-01, PDF em /static/, proibido pelo robots.txt)
```

O único erro listado é a última tentativa dos repetitivos do TST, de 30/11, que está fora da coleta até o brief 026. Não havia suspensão nem quebra pendente.

**`copia-seguranca` real:** recusou com saída 2, como especificado.

```
cópia recusada: destino_copia não está configurado em config/config.toml; o destino da cópia é decisão do dono (pendência do ESTADO_ATUAL)
```

**Prova real de cópia e restauração**, em pasta temporária fora do repositório (scratchpad da sessão), chamando `copiar` e `restaurar` com um destino passado direto:

| Medida | Valor |
|---|---|
| `dados/` | 208 MB |
| Arquivo gerado | `claw_precedentes_20261201-172258.tar.gz`, 32,3 MB, em 12,0 s |
| Restauração | 2,9 s |
| Arquivos no manifesto | 9.804, todos com a mesma impressão |
| `PRAGMA integrity_check` | `ok` |
| Contagens | enunciado 8.499; versao_enunciado 8.407; evento 10.773; captura 4.266; fonte 50; salto_numeracao 168; execucao_evento 517 |
| Problemas | nenhum |

A pasta restaurada foi apagada depois da conferência, porque era cópia temporária no scratchpad e não dado do projeto.

**Lista de verificação do brief:**
1. Gate verde: sim.
2. Testes da cópia e da restauração em pasta temporária: sim (7).
3. `situacao` real no relatório: sim.

## Pendências

- **`destino_copia` é decisão do dono.** Para ativar a cópia, acrescente ao `config/config.toml` a linha abaixo, com o caminho de um disco ou pasta fora de `dados/`:

  ```
  destino_copia = "/Volumes/SEU_DISCO/copias_claw_precedentes"
  ```

  Depois, a primeira cópia e a restauração conferida:

  ```
  uv run python -m claw_precedentes.cli copia-seguranca
  uv run python -m claw_precedentes.cli restaurar-copia <arquivo gerado> /tmp/conferencia_claw
  ```

- O teste real com o destino definitivo fica `aguardando: destino_copia definido pelo dono`.

## Decisões tomadas sem o dono

1. **`.tar.gz` em vez de `.tar.zst`,** porque o `zstd` não está na biblioteca padrão das versões de Python do projeto. O brief prevê essa troca.
2. **Lista de fontes sem coleta automática em vocabulário** (`certificacao.json`), e não no código, conforme o `AGENTS` 5. Ela repete as datas e os motivos dos relatórios 011 a 017.
3. **Prova real em pasta temporária** antes do destino definitivo. Ela não grava nada no repositório nem em `dados/` e mostra que cópia e restauração funcionam com os dados reais (9.804 arquivos).
4. **A restauração também recusa a pasta acima de `dados/`,** e não só `dados/` e suas subpastas. Restaurar ali misturaria a cópia com o projeto.
5. **A cópia recusa sobrescrever** um arquivo com o mesmo nome. Duas cópias no mesmo segundo não se apagam.
