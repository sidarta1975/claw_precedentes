import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import AcessoBloqueado, ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import tjba_sumulas

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjba"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "sumulas.html").read_text(encoding="utf-8")
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == tjba_sumulas.URL_PAGINA:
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


def _convertida(conexao: sqlite3.Connection, external_id: str) -> object:
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados["situacao_convertida"]


def test_sumulas_tjba(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjba_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TJBA:SUMULA:1'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == "Enunciado inventado um, com\xa0espaço."
    assert json.loads(campos)["orgao"] == "Tribunal Pleno"
    assert _convertida(conexao, "TJBA:SUMULA:1") == "vigente"
    assert _convertida(conexao, "TJBA:SUMULA:3") == "cancelado"
    segunda = tjba_sumulas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_bloco_sem_enunciado_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("Enunciado inventado três.", "", 1)
    resultado = tjba_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1


def test_sem_blocos_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = "<html><body>nada</body></html>"
    with pytest.raises(tjba_sumulas.FonteInvalida):
        tjba_sumulas.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_e_inspecionar(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    assert tjba_sumulas.inspecionar(cliente)["ausentes"] == [2]
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        tjba_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 0
