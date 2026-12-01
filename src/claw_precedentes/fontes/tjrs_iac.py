"""Fonte: IAC do TJRS pela página de temas admitidos (``/institu/nurer/iac.php``)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.fontes import tjrs_temas as temas

TRIBUNAL = temas.TRIBUNAL
CONFIG = temas.ConfigTemas(
    fonte_id="tjrs-iac",
    especie="IAC",
    pagina="iac.php",
    rotulo_numero="Tema IAC",
    descricao="TJRS — IAC pela página de temas admitidos (/institu/nurer/iac.php)",
)
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas da página."""
    return temas.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Totais e três temas, sem gravar no banco."""
    return temas.inspecionar(cliente, CONFIG)
