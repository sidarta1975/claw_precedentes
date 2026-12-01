"""Fonte: súmulas do TJDFT pela página oficial (``/consultas/jurisprudencia/sumulas``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import trf2_paginas_sumulas as paginas

CONFIG = paginas.ConfigPagina(
    fonte_id="tjdft-sumulas",
    tribunal="TJDFT",
    url="https://www.tjdft.jus.br/consultas/jurisprudencia/sumulas/sumulas-do-tjdft",
    descricao="TJDFT — súmulas pela página oficial",
    sem_marca="Sem marca de situação na página de súmulas do TJDFT",
)
TRIBUNAL = CONFIG.tribunal
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas da página."""
    return paginas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Página e três súmulas, sem gravar no banco."""
    return paginas.inspecionar(cliente, CONFIG)
