"""Fonte: temas de IRDR do TJAM pelo artigo do NUGEP (``?showall=1``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tjam_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="tjam-irdr",
    especie="IRDR",
    url="https://www.tjam.jus.br/index.php/consultas-nugep/irdr-nugep?showall=1",
    descricao="TJAM — temas de IRDR pelo artigo do NUGEP",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas do artigo."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Artigo e três temas, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
