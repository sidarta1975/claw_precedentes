import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import tjrs_iac, tjrs_irdr

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjrs"
HOJE = date(2026, 12, 1)


def _responder(pedido: httpx.Request) -> httpx.Response:
    paginas = {tjrs_irdr.CONFIG.url_lista: "irdr.html", tjrs_iac.CONFIG.url_lista: "iac.html"}
    nome = paginas.get(str(pedido.url))
    if nome is None:
        return httpx.Response(404)
    conteudo = (FIXTURES / nome).read_text(encoding="utf-8").encode("latin-1")
    return httpx.Response(
        200, content=conteudo, headers={"content-type": "text/html; charset=iso-8859-1"}
    )


@pytest.fixture
def ambiente(tmp_path: Path) -> Iterator[tuple[sqlite3.Connection, Path, ClienteHttp]]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    config = Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    cliente = ClienteHttp(config, transporte=httpx.MockTransport(_responder), dormir=lambda _: None)
    yield conexao, tmp_path, cliente
    cliente.fechar()
    conexao.close()


def _versao(
    conexao: sqlite3.Connection, pasta: Path, eid: str
) -> tuple[str, str, dict[str, object]]:
    tipo, caminho, campos = conexao.execute(
        "SELECT texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = ?",
        (eid,),
    ).fetchone()
    return tipo, (pasta / caminho).read_text(encoding="utf-8"), json.loads(campos)


def _convertida(conexao: sqlite3.Connection, eid: str) -> object:
    dados = conexao.execute(
        "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'", (eid,)
    ).fetchone()[0]
    return json.loads(dados)["situacao_convertida"]


def test_irdr(ambiente: tuple[sqlite3.Connection, Path, ClienteHttp]) -> None:
    conexao, pasta, cliente = ambiente
    resultado = tjrs_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    tipo, texto, campos = _versao(conexao, pasta, "TJRS:IRDR:1")
    assert (tipo, texto) == ("TESE", "Tese inventada um.")
    rotulos = {c["rotulo"]: c["valor"] for c in campos["campos"]}  # type: ignore[attr-defined]
    assert rotulos["NUT"] == "8.21.1.000001"
    assert rotulos["Assuntos"] == "1 - Assunto inventado\n2 - Outro assunto"
    tipo, texto, _ = _versao(conexao, pasta, "TJRS:IRDR:3")
    assert (tipo, texto) == ("QUESTAO", "Questão inventada 3.")
    assert _convertida(conexao, "TJRS:IRDR:1") == "vigente"
    assert _convertida(conexao, "TJRS:IRDR:3") == "afetado"
    segunda = tjrs_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_iac(ambiente: tuple[sqlite3.Connection, Path, ClienteHttp]) -> None:
    conexao, pasta, cliente = ambiente
    tjrs_iac.coletar(conexao, pasta, cliente, HOJE)
    assert _versao(conexao, pasta, "TJRS:IAC:1")[1] == "Tese IAC."
    assert _convertida(conexao, "TJRS:IAC:1") == "vigente"
    assert tjrs_iac.inspecionar(cliente)["temas"] == 1
