import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar


@pytest.fixture
def caminho_banco(tmp_path: Path) -> Path:
    caminho = tmp_path / "teste.db"
    conexao = abrir_para_migracao(caminho)
    aplicar(conexao)
    conexao.close()
    return caminho


@pytest.fixture
def banco(caminho_banco: Path) -> Iterator[sqlite3.Connection]:
    conexao = abrir(caminho_banco)
    yield conexao
    conexao.close()
