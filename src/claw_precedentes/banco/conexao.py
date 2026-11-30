"""Conexões com o banco SQLite.

A conexão comum recusa ``UPDATE``, ``DELETE``, ``DROP`` e ``ALTER`` em qualquer
tabela: o histórico só cresce. A conexão de migração só permite criar tabelas e
índices e registrar a migração em ``schema_versao``.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_PROIBIDAS = {
    sqlite3.SQLITE_UPDATE,
    sqlite3.SQLITE_DELETE,
    sqlite3.SQLITE_DROP_TABLE,
    sqlite3.SQLITE_DROP_INDEX,
    sqlite3.SQLITE_DROP_VIEW,
    sqlite3.SQLITE_DROP_TRIGGER,
    sqlite3.SQLITE_DROP_TEMP_TABLE,
    sqlite3.SQLITE_DROP_TEMP_INDEX,
    sqlite3.SQLITE_DROP_TEMP_VIEW,
    sqlite3.SQLITE_DROP_TEMP_TRIGGER,
    sqlite3.SQLITE_ALTER_TABLE,
}
_CATALOGO = {"sqlite_master", "sqlite_schema", "sqlite_temp_master", "sqlite_sequence"}
_LEITURA = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_PRAGMA,
    sqlite3.SQLITE_TRANSACTION,
    sqlite3.SQLITE_SAVEPOINT,
}
_CRIACAO = {sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_REINDEX}
_NOME = re.compile(r"[a-z_][a-z0-9_]*")


def agora_utc() -> str:
    """Momento atual em ISO 8601 UTC, com milissegundos."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _autorizador_comum(acao: int, arg1: str | None, *_: Any) -> int:
    if acao in _PROIBIDAS and arg1 not in _CATALOGO:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _autorizador_migracao(acao: int, arg1: str | None, *_: Any) -> int:
    if acao in _LEITURA or acao in _CRIACAO:
        return sqlite3.SQLITE_OK
    if arg1 in _CATALOGO and acao in {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE}:
        return sqlite3.SQLITE_OK
    if acao == sqlite3.SQLITE_INSERT and arg1 == "schema_versao":
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _abrir(caminho: Path) -> sqlite3.Connection:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA journal_mode=WAL")
    conexao.execute("PRAGMA foreign_keys=OFF")
    conexao.execute("PRAGMA busy_timeout=5000")
    return conexao


def abrir(caminho: Path) -> sqlite3.Connection:
    """Abre o banco para uso normal: só leitura e inserção."""
    conexao = _abrir(caminho)
    conexao.set_authorizer(_autorizador_comum)
    return conexao


def abrir_para_migracao(caminho: Path) -> sqlite3.Connection:
    """Abre o banco só para criar tabelas e índices e registrar migrações."""
    conexao = _abrir(caminho)
    conexao.set_authorizer(_autorizador_migracao)
    return conexao


def mais_recente(
    conexao: sqlite3.Connection, tabela: str, chave: str, valor: object
) -> sqlite3.Row | None:
    """Linha mais recente de ``tabela`` em que ``chave = valor`` (versão vigente)."""
    for nome in (tabela, chave):
        if not _NOME.fullmatch(nome):
            raise ValueError(f"nome inválido: {nome!r}")
    linha: sqlite3.Row | None = conexao.execute(
        f"SELECT * FROM {tabela} WHERE {chave} = ? ORDER BY criado_em DESC, id DESC LIMIT 1",
        (valor,),
    ).fetchone()
    return linha
