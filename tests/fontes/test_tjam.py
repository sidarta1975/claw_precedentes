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
from claw_precedentes.fontes import tjam_irdr, tjam_temas

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjam"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "irdr.html").read_text(encoding="utf-8")

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        if str(pedido.url) == tjam_irdr.CONFIG.url:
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


def test_irdr_tjam(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjam_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["tipos_texto"] == {"TESE": 1, "QUESTAO": 1}
    linhas = dict(conexao.execute("SELECT external_id, caminho_txt FROM versao_enunciado"))
    assert (pasta / linhas["TJAM:IRDR:3"]).read_text(encoding="utf-8") == "Questão inventada três."
    segunda = tjam_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert segunda["contagens"].get("versoes_novas", 0) == 0


def test_sem_tabelas_de_tema_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = "<html><body><table><tr><td>x</td></tr></table></body></html>"
    with pytest.raises(tjam_temas.FonteInvalida):
        tjam_irdr.coletar(conexao, pasta, cliente, HOJE)
