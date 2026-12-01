"""Fonte: temas de IRDR do TJMS pela página do NUGEPNAC (``/nugepnac/irdr``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tjms_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="tjms-irdr",
    especie="IRDR",
    url="https://www.tjms.jus.br/nugepnac/irdr",
    descricao="TJMS — temas de IRDR pela página do NUGEPNAC",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas da página."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Página e três temas, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
