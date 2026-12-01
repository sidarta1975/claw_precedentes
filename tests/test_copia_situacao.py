import sqlite3
import tarfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from claw_precedentes import copia, registro, situacao
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.config import validar


def _dados(tmp_path: Path) -> Path:
    pasta = tmp_path / "dados"
    migracao = abrir_para_migracao(pasta / "claw_precedentes.db")
    aplicar(migracao)
    migracao.close()
    conexao = abrir(pasta / "claw_precedentes.db")
    conexao.execute(
        "INSERT INTO captura (criado_em, fonte_id, url, sha256_bytes, tamanho_bytes,"
        " caminho_arquivo, execucao_id) VALUES ('2026-12-01T00:00:00Z', 'f',"
        " 'https://exemplo.invalid/', 'sha256:0', 0, 'capturas/x.html', 'e1')"
    )
    captura = int(conexao.execute("SELECT max(id) FROM captura").fetchone()[0])
    registro.registrar_versao(
        conexao,
        pasta,
        registro.Enunciado("TRF4:SUMULA:2", "TRF4", "SUMULA", None, "2", "f"),
        "Texto inventado.",
        "ENUNCIADO",
        {},
        captura,
        "e1",
        situacao="Cancelada",
    )
    registro.registrar_saltos(conexao, "TRF4", "SUMULA", {2}, "teste", "2026-12-01", "teste")
    conexao.commit()
    conexao.close()
    (pasta / "capturas").mkdir(exist_ok=True)
    (pasta / "capturas" / "x.html").write_text("<html>inventado</html>", encoding="utf-8")
    return pasta


def test_copia_recusa_sem_destino(tmp_path: Path) -> None:
    with pytest.raises(copia.CopiaRecusada, match="destino_copia"):
        copia.copiar(_dados(tmp_path), None)


def test_copia_recusa_destino_dentro_dos_dados(tmp_path: Path) -> None:
    dados = _dados(tmp_path)
    with pytest.raises(copia.CopiaRecusada):
        copia.copiar(dados, dados / "copias")


def test_copia_e_restauracao_conferidas(tmp_path: Path) -> None:
    dados = _dados(tmp_path)
    agora = datetime(2026, 12, 1, 12, 0, 0, tzinfo=UTC)
    saida = copia.copiar(dados, tmp_path / "copias", agora)
    assert saida.name == "claw_precedentes_20261201-120000.tar.gz"
    resultado = copia.restaurar(saida, tmp_path / "restaurado", dados)
    assert resultado.ok, resultado.problemas
    assert resultado.integridade == "ok"
    assert resultado.contagens["enunciado"] == 1
    assert (tmp_path / "restaurado" / "capturas" / "x.html").exists()
    textos = list((tmp_path / "restaurado" / "textos").rglob("*.txt"))
    assert len(textos) == 1


def test_restauracao_detecta_arquivo_alterado(tmp_path: Path) -> None:
    dados = _dados(tmp_path)
    saida = copia.copiar(dados, tmp_path / "copias")
    adulterada = tmp_path / "adulterada.tar.gz"
    with tarfile.open(saida, "r:gz") as origem, tarfile.open(adulterada, "w:gz") as destino:
        for membro in origem.getmembers():
            arquivo = origem.extractfile(membro)
            if membro.name == "capturas/x.html":
                conteudo = b"<html>outro</html>"
                membro.size = len(conteudo)
                import io

                destino.addfile(membro, io.BytesIO(conteudo))
            else:
                destino.addfile(membro, arquivo)
    resultado = copia.restaurar(adulterada, tmp_path / "r", dados)
    assert not resultado.ok
    assert resultado.problemas == ["impressão diferente: capturas/x.html"]


def test_restauracao_nunca_sobre_dados(tmp_path: Path) -> None:
    dados = _dados(tmp_path)
    saida = copia.copiar(dados, tmp_path / "copias")
    with pytest.raises(copia.CopiaRecusada):
        copia.restaurar(saida, dados / "sub", dados)
    with pytest.raises(copia.CopiaRecusada):
        copia.restaurar(saida, dados, dados)
    (tmp_path / "cheia").mkdir()
    (tmp_path / "cheia" / "a").write_text("x", encoding="utf-8")
    with pytest.raises(copia.CopiaRecusada):
        copia.restaurar(saida, tmp_path / "cheia", dados)


def test_situacao_so_le(tmp_path: Path) -> None:
    dados = _dados(tmp_path)
    conexao = situacao.abrir_leitura(dados / "claw_precedentes.db")
    with pytest.raises(sqlite3.OperationalError):
        conexao.execute("INSERT INTO fonte (criado_em, fonte_id) VALUES ('x', 'y')")
    resultado = situacao.situacao(conexao)
    conexao.close()
    grupo = resultado["por_tribunal"][0]
    assert (grupo["tribunal"], grupo["especie"], grupo["enunciados"], grupo["saltos"]) == (
        "TRF4",
        "SUMULA",
        1,
        1,
    )
    assert grupo["nivel"] == "CERTIFICADO_COM_RESSALVAS"
    assert any(s["tribunal"] == "TSE" for s in resultado["sem_coleta"])
    assert any("TRF4 SUMULA" in linha for linha in situacao.resumo(resultado))


def test_config_destino_copia(tmp_path: Path) -> None:
    config = validar({"contato_robo": "x", "destino_copia": "copias"}, tmp_path)
    assert config.destino_copia == tmp_path / "copias"
    assert validar({"contato_robo": "x"}, tmp_path).destino_copia is None
