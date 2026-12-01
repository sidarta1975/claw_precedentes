"""Fonte: IRDR do TJRJ pela API pública do Portal do Conhecimento (``obterPrecedentesIrdr``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tjrj_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="tjrj-irdr",
    especie="IRDR",
    metodo="obterPrecedentesIrdr",
    descricao="TJRJ — IRDR pela API do Portal do Conhecimento",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os itens da API."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Totais e três itens, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
