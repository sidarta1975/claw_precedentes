"""Fonte: IRDR do TJSP pela lista e pelas páginas de detalhe do NUGEPNAC (``/NugepNac/Irdr``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tjsp_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="tjsp-irdr",
    especie="IRDR",
    caminho="Irdr",
    descricao="TJSP — IRDR pela lista e páginas do NUGEPNAC",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas da lista."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lista e três páginas, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
