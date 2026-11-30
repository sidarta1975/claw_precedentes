"""Guarda dos bytes originais de cada resposta e registro em ``captura``."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from claw_precedentes.banco.conexao import agora_utc
from claw_precedentes.padronizacao import sha256_bytes

_EXTENSOES = {"text/csv": "csv", "application/json": "json", "text/html": "html"}


@dataclass(frozen=True)
class Captura:
    id: int
    fonte_id: str
    url: str
    sha256: str
    caminho: str
    conteudo: bytes
    tipo_conteudo: str | None
    reaproveitada: bool


def _extensao(url: str, tipo: str | None) -> str:
    sufixo = Path(urlsplit(url).path).suffix.lower().lstrip(".")
    if sufixo in {"csv", "json", "html", "pdf", "txt", "xml"}:
        return sufixo
    base = (tipo or "").split(";")[0].strip().lower()
    return _EXTENSOES.get(base, "bin")


def guardar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    fonte_id: str,
    url: str,
    resposta: httpx.Response,
    execucao_id: str,
) -> Captura:
    """Grava os bytes (se ainda não existem) e registra a captura."""
    conteudo = resposta.content
    sha = sha256_bytes(conteudo)
    tipo = resposta.headers.get("Content-Type")
    anterior = conexao.execute(
        "SELECT caminho_arquivo FROM captura WHERE sha256_bytes = ? AND fonte_id = ?"
        " ORDER BY id LIMIT 1",
        (sha, fonte_id),
    ).fetchone()
    if anterior is not None and (pasta_dados / anterior[0]).exists():
        caminho = str(anterior[0])
        reaproveitada = True
    else:
        carimbo = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        hexa = sha.removeprefix("sha256:")
        caminho = f"capturas/{fonte_id}/{carimbo}_{hexa[:12]}.{_extensao(url, tipo)}"
        destino = pasta_dados / caminho
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        reaproveitada = False
    cursor = conexao.execute(
        "INSERT INTO captura (criado_em, ferramenta, fonte_id, url, http_status, tipo_conteudo,"
        " sha256_bytes, tamanho_bytes, caminho_arquivo, execucao_id)"
        " VALUES (?, 'coleta.captura', ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            fonte_id,
            url,
            resposta.status_code,
            tipo,
            sha,
            len(conteudo),
            caminho,
            execucao_id,
        ),
    )
    assert cursor.lastrowid is not None
    return Captura(cursor.lastrowid, fonte_id, url, sha, caminho, conteudo, tipo, reaproveitada)
