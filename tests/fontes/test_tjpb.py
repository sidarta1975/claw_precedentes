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
from claw_precedentes.fontes import tjpb_irdr

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjpb"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "irdr.html").read_text(encoding="utf-8")

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        if str(pedido.url) == tjpb_irdr.URL_PAGINA:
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


def test_irdr_tjpb(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjpb_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["tipos_texto"] == {"QUESTAO": 1, "TESE": 1}
    linhas = dict(
        conexao.execute("SELECT external_id, texto_tipo FROM versao_enunciado").fetchall()
    )
    assert linhas == {"TJPB:IRDR:3": "QUESTAO", "TJPB:IRDR:1": "TESE"}
    segunda = tjpb_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert segunda["contagens"].get("versoes_novas", 0) == 0


def test_rotulos_fora_do_padrao_param(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("<td>Decisões</td>", "<td>Outro</td>", 1)
    with pytest.raises(tjpb_irdr.FonteInvalida):
        tjpb_irdr.coletar(conexao, pasta, cliente, HOJE)
