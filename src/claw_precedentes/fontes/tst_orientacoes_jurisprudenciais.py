"""Fonte: OJs do TST (Pleno/OE, SBDI-1, SBDI-1 transitória, SBDI-2 e SDC), pelo Livro (RTF)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tst_livro

FONTE_ID = "tst-ojs"
TRIBUNAL = tst_livro.TRIBUNAL
CONFIG = tst_livro.ConfigLivro(
    fonte_id=FONTE_ID,
    rotulos=("OJ-TP/OE", "OJ-SDI1", "OJ-SDI1T", "OJ-SDI2", "OJ-SDC"),
    descricao="TST — orientações jurisprudenciais (Livro de Súmulas, OJs e PNs, versão RTF)",
    registra_rotulos_desconhecidos=True,
)


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta as OJs do TST, numeradas por órgão."""
    return tst_livro.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê o Livro sem gravar e mostra totais, situações e exemplos das OJs por órgão."""
    return tst_livro.inspecionar(cliente, CONFIG)
