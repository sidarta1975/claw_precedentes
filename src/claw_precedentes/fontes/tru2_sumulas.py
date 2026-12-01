"""Fonte: súmulas da TRU da 2ª Região pela página do TRF2 (``/trf2/artigo/pres/sumulas``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import trf2_paginas_sumulas as paginas

CONFIG = paginas.ConfigPagina(
    fonte_id="tru2-sumulas",
    tribunal="TRU2",
    url="https://www.trf2.jus.br/trf2/artigo/pres/sumulas",
    descricao="TRU2 — súmulas da Turma Regional de Uniformização pela página do TRF2",
    sem_marca="Sem marca de situação na página de súmulas da TRU2",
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
