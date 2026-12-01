"""Fonte: IRDR do TRF5 pelo PDF de levantamento do NUGEPNAC (regra trf5_v1)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import trf5_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="trf5-irdr",
    especie="IRDR",
    marca_pdf="Levantamento_de_quantitativo_de_IRDRs",
    descricao="TRF5 — IRDR pelo PDF de levantamento do NUGEPNAC (regra trf5_v1)",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os itens do PDF."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """PDF e três itens, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
