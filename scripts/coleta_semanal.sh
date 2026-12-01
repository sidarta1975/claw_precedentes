#!/usr/bin/env bash
# Coleta semanal (brief 030): roda todas as fontes, em sequência e isoladas, e depois a
# cópia de segurança, se o destino estiver configurado (destino_copia em config/config.toml).
set -u
cd "$(dirname "$0")/.." || exit 1
uv run python -m claw_precedentes.cli coletar todas
codigo=$?
if uv run python -c "import sys; from claw_precedentes.config import carregar_config; sys.exit(0 if carregar_config().destino_copia else 1)"; then
  uv run python -m claw_precedentes.cli copia-seguranca || codigo=$?
else
  echo "copia-seguranca pulada: destino_copia não configurado"
fi
uv run python -m claw_precedentes.cli situacao > /dev/null || true
exit "$codigo"
