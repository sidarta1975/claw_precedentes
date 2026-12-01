"""Fonte: IAC do TRF4 pela lista oficial (``controlador.php?acao=iac_listar``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import trf4_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="trf4-iac",
    especie="IAC",
    acao="iac_listar",
    descricao="TRF4 — IAC pela lista oficial (acao=iac_listar)",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas da lista."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lista e três temas, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
