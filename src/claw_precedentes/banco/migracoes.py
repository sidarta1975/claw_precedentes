"""Aplicação das migrações SQL em ordem, uma única vez cada."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from claw_precedentes.banco.conexao import agora_utc

PASTA_SQL = Path(__file__).parent / "sql"
_ARQUIVO = re.compile(r"(\d{4})_[a-z0-9_]+\.sql")
_TABELA_VERSAO = "0010_schema_versao.sql"


def arquivos() -> list[Path]:
    """Arquivos de migração em ordem numérica."""
    lista = sorted(p for p in PASTA_SQL.iterdir() if _ARQUIVO.fullmatch(p.name))
    numeros = [p.name[:4] for p in lista]
    if len(numeros) != len(set(numeros)):
        raise ValueError("números de migração repetidos")
    return lista


def _existe_tabela(conexao: sqlite3.Connection, nome: str) -> bool:
    linha = conexao.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (nome,)
    ).fetchone()
    return linha is not None


def _executar(conexao: sqlite3.Connection, arquivo: Path) -> None:
    conexao.executescript(arquivo.read_text(encoding="utf-8"))
    conexao.execute(
        "INSERT INTO schema_versao (criado_em, numero, arquivo) VALUES (?, ?, ?)",
        (agora_utc(), int(arquivo.name[:4]), arquivo.name),
    )
    conexao.commit()


def aplicar(conexao: sqlite3.Connection) -> list[str]:
    """Aplica as migrações pendentes e devolve os nomes dos arquivos aplicados."""
    lista = arquivos()
    aplicadas: list[str] = []
    if not _existe_tabela(conexao, "schema_versao"):
        _executar(conexao, PASTA_SQL / _TABELA_VERSAO)
        aplicadas.append(_TABELA_VERSAO)
    feitas = {r[0] for r in conexao.execute("SELECT arquivo FROM schema_versao")}
    for arquivo in lista:
        if arquivo.name not in feitas:
            _executar(conexao, arquivo)
            aplicadas.append(arquivo.name)
    return aplicadas
