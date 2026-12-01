"""Diário de execuções em ``execucao_evento``."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from typing import Any

from claw_precedentes.banco.conexao import agora_utc


def _gravar(
    conexao: sqlite3.Connection,
    execucao_id: str,
    fase: str,
    modulo: str,
    fonte_id: str | None,
    contagens: dict[str, Any] | None = None,
    ponto_retomada: str | None = None,
    erro: str | None = None,
) -> None:
    conexao.execute(
        "INSERT INTO execucao_evento (criado_em, ferramenta, execucao_id, fase, modulo, fonte_id,"
        " contagens_json, ponto_retomada, erro) VALUES (?, 'execucao', ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            execucao_id,
            fase,
            modulo,
            fonte_id,
            json.dumps(contagens or {}, ensure_ascii=False, sort_keys=True),
            ponto_retomada,
            erro,
        ),
    )
    conexao.commit()


def iniciar(conexao: sqlite3.Connection, modulo: str, fonte_id: str | None) -> str:
    execucao_id = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8]
    _gravar(conexao, execucao_id, "INICIADA", modulo, fonte_id)
    return execucao_id


def ponto(
    conexao: sqlite3.Connection,
    execucao_id: str,
    modulo: str,
    fonte_id: str | None,
    contagens: dict[str, int],
    ponto_retomada: str,
) -> None:
    _gravar(conexao, execucao_id, "PONTO", modulo, fonte_id, contagens, ponto_retomada)


def concluir(
    conexao: sqlite3.Connection,
    execucao_id: str,
    modulo: str,
    fonte_id: str | None,
    contagens: dict[str, int],
) -> None:
    """Grava a conclusão; em coleta, fecha a memória da fonte (brief 027) antes."""
    dados: dict[str, Any] = dict(contagens)
    if modulo == "coleta":
        from claw_precedentes import registro

        dados["memoria"] = registro.fechar_memoria(conexao, execucao_id, fonte_id)
    _gravar(conexao, execucao_id, "CONCLUIDA", modulo, fonte_id, dados)


def falhar(
    conexao: sqlite3.Connection,
    execucao_id: str,
    modulo: str,
    fonte_id: str | None,
    contagens: dict[str, int],
    erro: str,
) -> None:
    conexao.rollback()
    from claw_precedentes import registro

    registro.descartar_memoria(execucao_id)
    _gravar(conexao, execucao_id, "ERRO", modulo, fonte_id, contagens, erro=erro)
