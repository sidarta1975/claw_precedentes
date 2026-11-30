import sqlite3
from pathlib import Path

import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao, mais_recente
from claw_precedentes.cli import main


def _evento(banco: sqlite3.Connection, criado_em: str, tipo: str = "COLETA") -> None:
    banco.execute(
        "INSERT INTO evento (criado_em, external_id, tipo_evento, dados_json) VALUES (?, ?, ?, ?)",
        (criado_em, "STJ:SUMULA:1", tipo, "{}"),
    )


def test_wal_e_busy_timeout(banco: sqlite3.Connection) -> None:
    assert banco.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert banco.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    assert banco.execute("PRAGMA foreign_keys").fetchone()[0] == 0


def test_insercao_permitida(banco: sqlite3.Connection) -> None:
    _evento(banco, "2026-11-29T00:00:00.000Z")
    banco.commit()
    assert banco.execute("SELECT COUNT(*) FROM evento").fetchone()[0] == 1


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE evento SET dados_json = '{\"x\": 1}'",
        "DELETE FROM evento",
        "DROP TABLE evento",
        "ALTER TABLE evento ADD COLUMN x TEXT",
        "UPDATE enunciado SET numero = '2'",
        "DELETE FROM schema_versao",
    ],
)
def test_alteracao_recusada(banco: sqlite3.Connection, sql: str) -> None:
    _evento(banco, "2026-11-29T00:00:00.000Z")
    with pytest.raises(sqlite3.DatabaseError):
        banco.execute(sql)


def test_check_tipo_evento(banco: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _evento(banco, "2026-11-29T00:00:00.000Z", tipo="INVENTADO")


def test_check_confianca(banco: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        banco.execute(
            "INSERT INTO evento (criado_em, tipo_evento, fonte_id, dados_json, confianca)"
            " VALUES ('2026-11-29T00:00:00.000Z', 'COLETA', 'f', '{}', 1.5)"
        )


def test_mais_recente(banco: sqlite3.Connection) -> None:
    _evento(banco, "2026-11-01T00:00:00.000Z")
    _evento(banco, "2026-11-03T00:00:00.000Z")
    _evento(banco, "2026-11-02T00:00:00.000Z")
    linha = mais_recente(banco, "evento", "external_id", "STJ:SUMULA:1")
    assert linha is not None
    assert linha["criado_em"] == "2026-11-03T00:00:00.000Z"
    assert mais_recente(banco, "evento", "external_id", "nada") is None
    with pytest.raises(ValueError):
        mais_recente(banco, "evento; DROP", "external_id", "x")


def test_migracao_so_cria(caminho_banco: Path) -> None:
    conexao = abrir_para_migracao(caminho_banco)
    with pytest.raises(sqlite3.DatabaseError):
        conexao.execute(
            "INSERT INTO evento (criado_em, tipo_evento, fonte_id, dados_json)"
            " VALUES ('x', 'COLETA', 'f', '{}')"
        )
    with pytest.raises(sqlite3.DatabaseError):
        conexao.execute("DROP TABLE evento")
    conexao.close()


def test_cli_iniciar_banco(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from claw_precedentes import cli
    from claw_precedentes.config import Config

    config = Config(tmp_path, "contato@exemplo.invalid", 2.0, 5.0, 3, "INFO")
    monkeypatch.setattr(cli, "carregar_config", lambda: config)
    assert main(["iniciar-banco"]) == 0
    assert "migrações aplicadas agora: 10" in capsys.readouterr().out
    assert main(["iniciar-banco"]) == 0
    assert "migrações aplicadas agora: 0" in capsys.readouterr().out
    conexao = abrir(tmp_path / "claw_precedentes.db")
    assert conexao.execute("SELECT COUNT(*) FROM schema_versao").fetchone()[0] == 10
    conexao.close()
