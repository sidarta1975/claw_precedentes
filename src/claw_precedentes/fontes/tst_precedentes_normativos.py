"""Fonte: precedentes normativos do TST (SDC), pelo Livro de Súmulas, OJs e PNs (RTF oficial)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tst_livro

FONTE_ID = "tst-precedentes-normativos"
TRIBUNAL = tst_livro.TRIBUNAL
CONFIG = tst_livro.ConfigLivro(
    fonte_id=FONTE_ID,
    rotulos=("PN",),
    descricao="TST — precedentes normativos (Livro de Súmulas, OJs e PNs, versão RTF)",
)


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta os precedentes normativos do TST."""
    return tst_livro.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê o Livro sem gravar e mostra totais, situações e exemplos dos precedentes normativos."""
    return tst_livro.inspecionar(cliente, CONFIG)
