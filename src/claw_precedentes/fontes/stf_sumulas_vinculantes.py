"""Fonte: súmulas vinculantes do STF pela página oficial (``sumariosumulas.asp?base=26``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import stf_paginas_sumulas as paginas

CONFIG = paginas.ConfigSumulasStf(
    fonte_id="stf-sumulas-vinculantes",
    especie="SUMULA_VINCULANTE",
    base=26,
    rotulo="Súmula Vinculante",
    descricao="STF — súmulas vinculantes pela página oficial (sumariosumulas.asp?base=26)",
    nome_lista="lista oficial de súmulas vinculantes do STF",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas vinculantes."""
    return paginas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lista e três páginas, sem gravar no banco."""
    return paginas.inspecionar(cliente, CONFIG)
