#!/usr/bin/env bash
# Fecha um brief: gate, conferência do escopo, commit e push.
# Uso:
#   scripts/fechar_tarefa.sh <numero_brief> <arquivo>...
#   scripts/fechar_tarefa.sh --documentos <numero_brief> <arquivo.md>...
#   scripts/fechar_tarefa.sh --inicial   (repositório sem commits: base do projeto)
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ "${1:-}" == "--inicial" ]]; then
    git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "rode git init antes" >&2; exit 2; }
    if git rev-parse --verify HEAD >/dev/null 2>&1; then
        echo "--inicial só serve para repositório sem commits" >&2
        exit 2
    fi
    ./verificar.sh
    codigo=()
    docs=()
    while IFS= read -r arquivo; do
        if [[ "$arquivo" == *.md ]]; then docs+=("$arquivo"); else codigo+=("$arquivo"); fi
    done < <(git ls-files --others --exclude-standard)
    git add -- "${codigo[@]}"
    git commit -m "base do projeto (código)"
    if [[ ${#docs[@]} -gt 0 ]]; then
        git add -- "${docs[@]}"
        git commit -m "base do projeto (documentos)"
    fi
    if git remote | grep -q .; then git push -u origin HEAD; else echo "sem repositório remoto configurado: commits feitos, push não executado"; fi
    exit 0
fi

documentos=0
if [[ "${1:-}" == "--documentos" ]]; then
    documentos=1
    shift
fi

if [[ $# -lt 2 ]]; then
    echo "uso: scripts/fechar_tarefa.sh [--documentos] <numero_brief> <arquivo>..." >&2
    exit 2
fi

numero=$(printf '%03d' "$((10#$1))")
shift
arquivos=("$@")

brief=$(ls docs/briefs/brief_claw_precedentes_"${numero}"_*.md 2>/dev/null | head -1 || true)
if [[ -z "$brief" ]]; then
    echo "brief $numero não encontrado em docs/briefs/" >&2
    exit 2
fi
assunto=$(basename "$brief" .md | sed -E "s/^brief_claw_precedentes_${numero}_//; s/_[0-9]{4}-[0-9]{2}-[0-9]{2}$//; s/_/ /g")

for arquivo in "${arquivos[@]}"; do
    if [[ ! -e "$arquivo" ]] && ! git ls-files --error-unmatch "$arquivo" >/dev/null 2>&1; then
        echo "arquivo não existe: $arquivo" >&2
        exit 2
    fi
    if [[ $documentos -eq 1 && "$arquivo" != *.md ]]; then
        echo "--documentos aceita só arquivos .md: $arquivo" >&2
        exit 2
    fi
    if [[ $documentos -eq 0 && "$arquivo" == *.md ]]; then
        echo "documento .md vai em commit separado, com --documentos: $arquivo" >&2
        exit 2
    fi
done

if [[ $documentos -eq 0 ]]; then
    ./verificar.sh

    fora=()
    while IFS= read -r alterado; do
        [[ -z "$alterado" || "$alterado" == *.md ]] && continue
        encontrado=0
        for arquivo in "${arquivos[@]}"; do
            if [[ "$alterado" == "$arquivo" || "$alterado" == "$arquivo"/* ]]; then
                encontrado=1
                break
            fi
        done
        [[ $encontrado -eq 0 ]] && fora+=("$alterado")
    done < <(git status --porcelain --untracked-files=all | sed -E 's/^.. //; s/^"(.*)"$/\1/; s/.* -> //')

    if [[ ${#fora[@]} -gt 0 ]]; then
        echo "arquivos alterados fora da lista do brief:" >&2
        printf '  %s\n' "${fora[@]}" >&2
        exit 1
    fi
    mensagem="brief $numero: $assunto (código)"
else
    mensagem="brief $numero: $assunto (documentos)"
fi

git add -- "${arquivos[@]}"
git commit -m "$mensagem"

if git remote | grep -q .; then
    git push -u origin HEAD
else
    echo "sem repositório remoto configurado: commit feito, push não executado"
fi
