#!/usr/bin/env bash
# Hook PreToolUse (Bash): commit, push, merge, reset e rebase só pelo scripts/fechar_tarefa.sh.
# Recebe o JSON da chamada na entrada padrão; saída 2 bloqueia e mostra o motivo ao Claude Code.
entrada=$(cat)
comando=$(printf '%s' "$entrada" | sed -nE 's/.*"command"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p')
if printf '%s' "$comando" | grep -qE '^[[:space:]]*(\./)?scripts/fechar_tarefa\.sh([[:space:]][^;&|`$]*)?$'; then
    exit 0
fi
if printf '%s' "$comando" | grep -qE '(^|[^[:alnum:]_-])git([[:space:]][^;&|]*)?[[:space:]](commit|push|merge|reset|rebase)([[:space:]]|$)'; then
    echo "bloqueado: commit, push, merge, reset e rebase só por scripts/fechar_tarefa.sh (AGENTS, seção 8)" >&2
    exit 2
fi
exit 0
