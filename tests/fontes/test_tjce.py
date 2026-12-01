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
from claw_precedentes.fontes import tjce_sumulas
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjce"
HOJE = date(2026, 12, 1)
URL_PDF = "https://portal.tjce.jus.br/uploads/2025/09/SUMULAS-2025.pdf"


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "pagina.html").read_text(encoding="utf-8")
        self.paginas: list[list[str]] = json.loads(
            (FIXTURES / "paginas.json").read_text(encoding="utf-8")
        )
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == tjce_sumulas.URL_PAGINA:
            return httpx.Response(
                200, content=self.pagina.encode("utf-8"), headers={"content-type": "text/html"}
            )
        if url == URL_PDF:
            return httpx.Response(200, content=gerar_pdf(self.paginas))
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


def _versao(conexao: sqlite3.Connection, pasta: Path, external_id: str) -> tuple[str, object]:
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado WHERE external_id = ?",
        (external_id,),
    ).fetchone()
    return (pasta / caminho).read_bytes().decode("utf-8"), json.loads(campos)


def _convertida(conexao: sqlite3.Connection, external_id: str) -> object:
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados["situacao_convertida"]


def test_sumulas_tjce_v1(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjce_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["contagens"]["sumulas_lidas"] == 3
    texto, _ = _versao(conexao, pasta, "TJCE:SUMULA:1")
    assert texto == (
        "Verbete inventado um, primeira linha \n"
        "e segunda linha. (Aprovada em Sessão inventada, DJ 06/12/2004, p. 9)."
    )
    texto, campos = _versao(conexao, pasta, "TJCE:SUMULA:3")
    assert texto == "Verbete inventado três. (Aprovada em sessão inventada)."
    assert campos["marca_situacao"] == "(Cancelada na Sessão inventada de 12/07/2018)"  # type: ignore[index]
    texto, _ = _versao(conexao, pasta, "TJCE:SUMULA:4")
    assert texto == "Verbete inventado quatro. (Aprovada em sessão inventada)."
    assert _convertida(conexao, "TJCE:SUMULA:1") == "vigente"
    assert _convertida(conexao, "TJCE:SUMULA:3") == "cancelado"
    assert _convertida(conexao, "TJCE:SUMULA:4") == "cancelado"
    segunda = tjce_sumulas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_pagina_vazia_no_meio_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas.insert(3, [])
    with pytest.raises(tjce_sumulas.FonteInvalida):
        tjce_sumulas.coletar(conexao, pasta, cliente, HOJE)


def test_link_ausente_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = "<html><body>nada</body></html>"
    with pytest.raises(tjce_sumulas.FonteInvalida):
        tjce_sumulas.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_e_inspecionar(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    relatorio = tjce_sumulas.inspecionar(cliente)
    assert relatorio["ausentes"] == [2]
    assert relatorio["sem_fim"] == []
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        tjce_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 0
