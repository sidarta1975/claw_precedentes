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
from claw_precedentes.fontes import tjms_irdr, tjms_temas

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjms"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "irdr.html").read_text(encoding="utf-8")
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == tjms_irdr.CONFIG.url:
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


def _coleta(conexao: sqlite3.Connection, external_id: str) -> dict[str, object]:
    dados: dict[str, object] = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados


def test_irdr_tjms(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjms_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    caminho, tipo, campos = conexao.execute(
        "SELECT caminho_txt, texto_tipo, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TJMS:IRDR:3'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == "Questão inventada três."
    assert tipo == "QUESTAO"
    assert json.loads(campos)["processo"] == "0000003-33.2020.8.12.0001/50000 (1)"
    assert _coleta(conexao, "TJMS:IRDR:1")["situacao"] == "Encerrado (B)"
    assert _coleta(conexao, "TJMS:IRDR:3")["situacao"] == tjms_irdr.CONFIG.sem_marca
    segunda = tjms_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_cartao_fora_do_padrao_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("Processo n.:", "Proc.:", 1)
    with pytest.raises(tjms_temas.FonteInvalida):
        tjms_irdr.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_e_inspecionar(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    assert tjms_irdr.inspecionar(cliente)["sem_linha_na_tabela"] == [3]
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        tjms_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 0
