"""Cópia de segurança e restauração conferida (brief 028).

A cópia junta, num ``.tar.gz`` com data no nome: o banco (copiado pela API de backup do
SQLite, consistente mesmo com o banco em uso), as capturas (``capturas/``) e os textos
(``textos/``), mais um ``manifesto.json`` com a impressão digital de cada arquivo e as
contagens das tabelas. A restauração extrai numa pasta nova (nunca sobre ``dados/``) e
confere manifesto, ``PRAGMA integrity_check`` e contagens.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

NOME_BANCO = "claw_precedentes.db"
PASTAS = ("capturas", "textos")
MANIFESTO = "manifesto.json"
TABELAS = (
    "enunciado",
    "versao_enunciado",
    "evento",
    "captura",
    "fonte",
    "salto_numeracao",
    "execucao_evento",
)


class CopiaRecusada(RuntimeError):
    """A cópia ou a restauração não pode ser feita (configuração ou destino inválidos)."""


@dataclass(frozen=True)
class Conferencia:
    """Resultado da restauração."""

    pasta: Path
    arquivos: int
    integridade: str
    contagens: dict[str, int]
    problemas: list[str]

    @property
    def ok(self) -> bool:
        """Verdadeiro se nada divergiu."""
        return not self.problemas and self.integridade == "ok"


def _sha256(caminho: Path) -> str:
    resumo = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1 << 20), b""):
            resumo.update(bloco)
    return "sha256:" + resumo.hexdigest()


def _contagens(banco: Path) -> dict[str, int]:
    conexao = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
    try:
        return {t: int(conexao.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in TABELAS}
    finally:
        conexao.close()


def copiar(pasta_dados: Path, destino: Path | None, agora: datetime | None = None) -> Path:
    """Gera ``<destino>/claw_precedentes_AAAAMMDD-HHMMSS.tar.gz`` e devolve o caminho."""
    if destino is None:
        raise CopiaRecusada(
            "destino_copia não está configurado em config/config.toml; o destino da cópia"
            " é decisão do dono (pendência do ESTADO_ATUAL)"
        )
    destino = destino.resolve()
    dados = pasta_dados.resolve()
    if destino == dados or dados in destino.parents:
        raise CopiaRecusada("destino_copia não pode ficar dentro da pasta de dados")
    banco = pasta_dados / NOME_BANCO
    if not banco.exists():
        raise CopiaRecusada(f"banco não encontrado: {banco}")
    destino.mkdir(parents=True, exist_ok=True)
    carimbo = (agora or datetime.now(UTC)).strftime("%Y%m%d-%H%M%S")
    saida = destino / f"claw_precedentes_{carimbo}.tar.gz"
    if saida.exists():
        raise CopiaRecusada(f"cópia já existe: {saida}")
    with tempfile.TemporaryDirectory() as tmp:
        copia_banco = Path(tmp) / NOME_BANCO
        origem = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
        alvo = sqlite3.connect(copia_banco)
        try:
            origem.backup(alvo)
        finally:
            alvo.close()
            origem.close()
        arquivos: dict[str, str] = {NOME_BANCO: _sha256(copia_banco)}
        lista: list[tuple[Path, str]] = [(copia_banco, NOME_BANCO)]
        for pasta in PASTAS:
            raiz = pasta_dados / pasta
            if not raiz.exists():
                continue
            for caminho in sorted(p for p in raiz.rglob("*") if p.is_file()):
                nome = caminho.relative_to(pasta_dados).as_posix()
                arquivos[nome] = _sha256(caminho)
                lista.append((caminho, nome))
        manifesto: dict[str, Any] = {
            "criado_em": carimbo,
            "contagens": _contagens(copia_banco),
            "arquivos": arquivos,
        }
        caminho_manifesto = Path(tmp) / MANIFESTO
        caminho_manifesto.write_text(
            json.dumps(manifesto, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        with tarfile.open(saida, "w:gz") as tar:
            tar.add(caminho_manifesto, arcname=MANIFESTO)
            for caminho, nome in lista:
                tar.add(caminho, arcname=nome)
    return saida


def restaurar(arquivo: Path, pasta: Path, pasta_dados: Path) -> Conferencia:
    """Restaura ``arquivo`` em ``pasta`` (nova ou vazia, fora de ``dados/``) e confere tudo."""
    pasta_r = pasta.resolve()
    dados = pasta_dados.resolve()
    if pasta_r == dados or dados in pasta_r.parents or pasta_r in dados.parents:
        raise CopiaRecusada("a restauração nunca escreve dentro de dados/ nem acima dela")
    if pasta.exists() and any(pasta.iterdir()):
        raise CopiaRecusada(f"a pasta de restauração precisa ser nova ou vazia: {pasta}")
    pasta.mkdir(parents=True, exist_ok=True)
    with tarfile.open(arquivo, "r:gz") as tar:
        tar.extractall(pasta, filter="data")
    problemas: list[str] = []
    manifesto = json.loads((pasta / MANIFESTO).read_text(encoding="utf-8"))
    for nome, impressao in manifesto["arquivos"].items():
        caminho = pasta / nome
        if not caminho.exists():
            problemas.append(f"faltando: {nome}")
        elif _sha256(caminho) != impressao:
            problemas.append(f"impressão diferente: {nome}")
    extras = (
        {p.relative_to(pasta).as_posix() for p in pasta.rglob("*") if p.is_file()}
        - set(manifesto["arquivos"])
        - {MANIFESTO}
    )
    problemas.extend(f"arquivo fora do manifesto: {nome}" for nome in sorted(extras))
    banco = pasta / NOME_BANCO
    conexao = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
    try:
        integridade = str(conexao.execute("PRAGMA integrity_check").fetchone()[0])
    finally:
        conexao.close()
    contagens = _contagens(banco)
    if contagens != manifesto["contagens"]:
        problemas.append(f"contagens diferentes: {contagens} ≠ {manifesto['contagens']}")
    return Conferencia(pasta, len(manifesto["arquivos"]), integridade, contagens, problemas)
