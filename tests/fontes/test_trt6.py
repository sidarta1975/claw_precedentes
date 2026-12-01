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
from claw_precedentes.fontes import trt6_teses, tru_teses

FIXTURES = Path(__file__).parents[1] / "fixtures" / "trt6"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "teses.html").read_text(encoding="utf-8")

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        if str(pedido.url) == trt6_teses.CONFIG.url:
            return httpx.Response(
                200, content=self.pagina.encode("utf-8"), headers={"content-type": "text/html"}
            )
        return httpx.Response(404)


Ambiente = tuple[sqlite3.Connection, Path, Site, ClienteHttp]


@pytest.fixture
def ambiente(tmp_path: Path) -> Iterator[Ambiente]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    site = Site()
    config = Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    cliente = ClienteHttp(
        config, transporte=httpx.MockTransport(site.responder), dormir=lambda _: None
    )
    yield conexao, tmp_path, site, cliente
    cliente.fechar()
    conexao.close()


def test_teses_trt6(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trt6_teses.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TRT06:TESE:1'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == "Texto inventado da tese um."
    dados = json.loads(campos)
    assert dados["titulo"] == "TESE Nº 1 – TÍTULO INVENTADO. VALIDADE."
    assert dados["publicacao"].startswith("Resolução Administrativa TRT nº 1/2016")
    coleta = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = 'TRT06:TESE:3'"
            " AND tipo_evento = 'COLETA'"
        ).fetchone()[0]
    )
    assert coleta["situacao_convertida"] == "vigente"
    segunda = trt6_teses.coletar(conexao, pasta, cliente, HOJE)
    assert segunda["contagens"].get("versoes_novas", 0) == 0


def test_sem_teses_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = "<html><body><p>nada</p></body></html>"
    with pytest.raises(tru_teses.FonteInvalida):
        trt6_teses.coletar(conexao, pasta, cliente, HOJE)
