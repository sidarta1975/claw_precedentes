import sqlite3
from pathlib import Path

from claw_precedentes.banco.conexao import abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar, arquivos

TABELAS = {
    "fonte",
    "captura",
    "enunciado",
    "versao_enunciado",
    "evento",
    "classificacao",
    "execucao_evento",
    "entrega",
    "salto_numeracao",
    "schema_versao",
}


def _tabelas(conexao: sqlite3.Connection) -> set[str]:
    return {r[0] for r in conexao.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def test_aplica_todas(tmp_path: Path) -> None:
    conexao = abrir_para_migracao(tmp_path / "b.db")
    aplicadas = aplicar(conexao)
    assert len(aplicadas) == len(arquivos()) == 10
    assert _tabelas(conexao) == TABELAS
    conexao.close()


def test_idempotente(tmp_path: Path) -> None:
    caminho = tmp_path / "b.db"
    conexao = abrir_para_migracao(caminho)
    aplicar(conexao)
    antes = conexao.execute("SELECT * FROM schema_versao ORDER BY id").fetchall()
    conexao.close()
    conexao = abrir_para_migracao(caminho)
    assert aplicar(conexao) == []
    depois = conexao.execute("SELECT * FROM schema_versao ORDER BY id").fetchall()
    assert [tuple(r) for r in antes] == [tuple(r) for r in depois]
    conexao.close()


def test_colunas_comuns(tmp_path: Path) -> None:
    conexao = abrir_para_migracao(tmp_path / "b.db")
    aplicar(conexao)
    comuns = {"id", "criado_em", "modelo", "prompt_versao", "ferramenta", "confianca"}
    for tabela in TABELAS - {"schema_versao"}:
        colunas = {r[1] for r in conexao.execute(f"PRAGMA table_info({tabela})")}
        assert comuns | {"versao_comum"} <= colunas, tabela
    conexao.close()


def test_indice_unico_external_id(tmp_path: Path) -> None:
    conexao = abrir_para_migracao(tmp_path / "b.db")
    aplicar(conexao)
    indices = conexao.execute("PRAGMA index_list(enunciado)").fetchall()
    assert any(r[1] == "enunciado_external_id" and r[2] == 1 for r in indices)
    conexao.close()
