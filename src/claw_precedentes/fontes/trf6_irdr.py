"""Fonte: IRDR do TRF6 pela tabela da página do NUGEPNAC."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import trf6_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="trf6-irdr",
    especie="IRDR",
    descricao="TRF6 — IRDR pela tabela da página do NUGEPNAC (número oficial ou processo)",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os incidentes da tabela."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Tabela e três incidentes, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
