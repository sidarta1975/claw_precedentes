"""Fonte: súmulas do TJSC pela tabela da página oficial de súmulas."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tabela_sumulas as tabela

CONFIG = tabela.ConfigTabela(
    fonte_id="tjsc-sumulas",
    tribunal="TJSC",
    url="https://www.tjsc.jus.br/web/jurisprudencia/sumulas-do-tjsc",
    descricao="TJSC — súmulas pela tabela da página oficial",
    sem_marca="Sem marca de situação na tabela de súmulas do TJSC",
)
TRIBUNAL = CONFIG.tribunal
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas da tabela."""
    return tabela.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Tabela e três súmulas, sem gravar no banco."""
    return tabela.inspecionar(cliente, CONFIG)
