import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from claw_precedentes import registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[tuple[sqlite3.Connection, Path]]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    yield conexao, tmp_path
    conexao.close()


def _versoes(conexao: sqlite3.Connection, pasta: Path) -> list[int]:
    conexao.execute(
        "INSERT INTO captura (criado_em, fonte_id, url, sha256_bytes, tamanho_bytes,"
        " caminho_arquivo, execucao_id) VALUES ('2026-12-01T00:00:00Z', 'tjsp-irdr',"
        " 'https://exemplo.invalid/', 'sha256:0', 0, 'x', 'exec')"
    )
    captura = int(conexao.execute("SELECT max(id) FROM captura").fetchone()[0])
    enunciado = registro.Enunciado("TJSP:IRDR:1", "TJSP", "IRDR", None, "1", "tjsp-irdr")
    for tipo, texto in (("QUESTAO", "Questão inventada."), ("TESE", "Tese inventada.")):
        registro.registrar_versao(
            conexao, pasta, enunciado, texto, tipo, {}, captura, "exec", situacao="MÉRITO JULGADO"
        )
    return [i for (i,) in conexao.execute("SELECT id FROM versao_enunciado ORDER BY id")]


def test_marca_uma_vez(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    errada, correta = _versoes(conexao, pasta)
    assert registro.marcar_erro_de_extracao(conexao, errada, correta, "exec") is True
    assert registro.marcar_erro_de_extracao(conexao, errada, correta, "exec") is False
    linha = conexao.execute(
        "SELECT external_id, dados_json FROM evento WHERE tipo_evento = 'REVISAO_HUMANA'"
    ).fetchall()
    assert len(linha) == 1
    assert linha[0][0] == "TJSP:IRDR:1"
    assert json.loads(linha[0][1]) == {
        "motivo": "erro de extração corrigido",
        "versao_id_errada": errada,
        "versao_id_correta": correta,
    }


def test_recusa_par_invalido(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    errada, correta = _versoes(conexao, pasta)
    with pytest.raises(ValueError):
        registro.marcar_erro_de_extracao(conexao, correta, errada, "exec")
    with pytest.raises(ValueError):
        registro.marcar_erro_de_extracao(conexao, errada, 999, "exec")
