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
from claw_precedentes.fontes import tjrj_irdr, tjrj_temas

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjrj"
HOJE = date(2026, 12, 1)


def _responder(pedido: httpx.Request) -> httpx.Response:
    if str(pedido.url) == tjrj_irdr.CONFIG.url:
        return httpx.Response(200, content=(FIXTURES / "irdr.json").read_bytes())
    return httpx.Response(404)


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


def test_irdr(ambiente: tuple[sqlite3.Connection, Path, ClienteHttp]) -> None:
    conexao, pasta, cliente = ambiente
    resultado = tjrj_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["tipos_texto"] == {"TESE": 1, "QUESTAO": 1}
    tipo, caminho, campos = conexao.execute(
        "SELECT texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TJRJ:IRDR:1'"
    ).fetchone()
    assert (tipo, (pasta / caminho).read_text(encoding="utf-8")) == ("TESE", "Tese inventada um.")
    assert json.loads(campos)["item_api"]["Processo"] == "0000001#ORGAO"
    segunda = tjrj_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_resposta_invalida() -> None:
    with pytest.raises(tjrj_temas.FonteInvalida):
        tjrj_temas.ler_resposta({"x": 1})
    with pytest.raises(tjrj_temas.FonteInvalida):
        tjrj_temas.ler_resposta([{"NumReper": "1"}])
