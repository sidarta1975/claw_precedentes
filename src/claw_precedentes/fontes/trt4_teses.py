"""Fonte: TRT4 — teses jurídicas prevalecentes (``/portais/trt4/tese-juridica-prevalecente``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import trt4_orientacoes as orientacoes

TRIBUNAL = orientacoes.TRIBUNAL
CONFIG = orientacoes.ConfigOrientacoes(
    fonte_id="trt4-teses",
    especie="TESE",
    caminho="tese-juridica-prevalecente",
    rotulo="Tese Jurídica Prevalecente",
    descricao="TRT4 — teses jurídicas prevalecentes pela página oficial",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os itens da página."""
    return orientacoes.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Totais e três itens, sem gravar no banco."""
    return orientacoes.inspecionar(cliente, CONFIG)
