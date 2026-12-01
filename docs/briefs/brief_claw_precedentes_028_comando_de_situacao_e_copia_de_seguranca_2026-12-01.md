# Brief 028 — Comando de situação e cópia de segurança

**Projeto:** `claw_precedentes` · **Data:** 2026-12-01 · **Depende de:** brief 027

## Objetivo

1. Um comando `situacao` que mostra, por tribunal e espécie:
   - última coleta e resultado;
   - totais;
   - saltos;
   - nível de certificação;
   - fontes bloqueadas e quebras pendentes.
2. Uma cópia de segurança do banco, das capturas e dos TXT, juntos, com teste de restauração (plano, etapa 1).

## Especificação

1. **`coletar` e `situacao`** usam só leitura do banco. A saída do `situacao` é texto curto e um JSON em `dados/relatorios/`.
2. **Cópia:**
   - `copia-seguranca` gera um arquivo com data em `<destino>/claw_precedentes_AAAAMMDD-HHMMSS.tar.zst` (ou `.tar.gz`, se o `zstd` não estiver disponível pela biblioteca padrão), com o banco copiado pela API de backup do SQLite;
   - o destino vem de `config.toml` (`destino_copia`). **Sem destino configurado, o comando recusa e explica.** O destino é decisão do dono, que é pendência do `ESTADO_ATUAL`.
3. **Restauração:** `restaurar-copia <arquivo> <pasta>` restaura numa pasta nova e confere o banco (contagens e `PRAGMA integrity_check`) e as impressões digitais dos arquivos. Nunca sobrescreve `dados/`.

## Condição

A parte de código roda sem condição. O teste real de restauração fica `aguardando: destino_copia definido pelo dono`.

## Aceite

1. Gate verde.
2. Testes da cópia e da restauração em pasta temporária.
3. `situacao` real no relatório.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com a fila, `CONTEXT` e `ESTADO_ATUAL` atualizados.

## Recomendação de execução

**Claude Sonnet 5.5.** Peça operacional, sem decisão jurídica.
