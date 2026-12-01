"""Consulta ao ``porteiro`` antes de cada lote que usa o Ollama.

Conforme ``~/github/porteiro_local/docs/INTEGRACAO.md`` (seções 4 e 6):

- código 0: rodar;
- código 1: consultar de novo a cada 60 s por até 15 min; depois rodar e registrar
  "rodou com memória cheia segundo o porteiro";
- código 2: o Ollama da porta não respondeu; não rodar (nunca iniciar nem reiniciar o Ollama);
- código 3, JSON ilegível, programa ausente ou tempo esgotado: seguir como se o porteiro não
  existisse e registrar aviso.
"""

from __future__ import annotations

import json
import logging
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

PYTHON = "/opt/homebrew/bin/python3"
PROGRAMA = str(Path.home() / "github" / "porteiro_local" / "bin" / "porteiro")
ESPERA_S = 60
LIMITE_S = 15 * 60


@dataclass(frozen=True)
class Decisao:
    """O que o lote faz depois da consulta."""

    rodar: bool
    codigo: int | None
    aviso: str | None
    resposta: dict[str, object] | None


def consultar(
    modelo: str, porta: int, executar: Callable[..., object] | None = None
) -> tuple[int | None, dict[str, object] | None]:
    """Consulta ``porteiro cabe <modelo> --porta <porta> --json``: (código, JSON) ou vazio."""
    rodar = executar or subprocess.run
    try:
        processo = rodar(
            [PYTHON, PROGRAMA, "cabe", modelo, "--porta", str(porta), "--json"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        resposta = json.loads(processo.stdout)  # type: ignore[attr-defined]
        return int(resposta["codigo_de_saida"]), resposta
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None, None


def decidir(
    modelo: str,
    porta: int,
    executar: Callable[..., object] | None = None,
    dormir: Callable[[float], None] = time.sleep,
) -> Decisao:
    """Aplica a regra padrão da integração e devolve se o lote roda."""
    esperado = 0.0
    while True:
        codigo, resposta = consultar(modelo, porta, executar)
        if codigo == 0:
            return Decisao(True, 0, None, resposta)
        if codigo == 2:
            return Decisao(False, 2, "Ollama da porta não respondeu segundo o porteiro", resposta)
        if codigo != 1:
            aviso = "porteiro indisponível ou com erro (código 3); seguindo sem ele"
            log.warning(aviso)
            return Decisao(True, codigo, aviso, resposta)
        if esperado >= LIMITE_S:
            aviso = "rodou com memória cheia segundo o porteiro"
            log.warning(aviso)
            return Decisao(True, 1, aviso, resposta)
        dormir(ESPERA_S)
        esperado += ESPERA_S
