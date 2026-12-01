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
from claw_precedentes.fontes import trt15_sumulas as fonte
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf

FIXTURES = Path(__file__).parents[1] / "fixtures" / "trt15"
HOJE = date(2026, 12, 1)
URL_PDF = (
    "https://trt15.jus.br/sites/portal/files/roles/servicos/atas-julgamento/"
    "s%C3%BAmulas/versao-compilada_SUMULAS_15-06-2026_0.pdf"
)


class Site:
    def __init__(self) -> None:
        self.html = (FIXTURES / "sumulas.html").read_text(encoding="utf-8")
        self.paginas: list[list[str]] = json.loads(
            (FIXTURES / "paginas.json").read_text(encoding="utf-8")
        )

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if url == fonte.URL_PAGINA:
            return httpx.Response(200, text=self.html)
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


def test_link_mais_recente() -> None:
    assert fonte.link_do_pdf((FIXTURES / "sumulas.html").read_text(encoding="utf-8")) == URL_PDF


def test_coleta_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = fonte.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["sumulas_lidas"] == 3
    assert resultado["contagens"]["sem_texto"] == 1
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TRT15:SUMULA:2'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == (
        "TÍTULO INVENTADO. Texto inventado dois, com\n(art. 1º da Lei Inventada) no meio."
    )
    assert json.loads(campos)["publicacao"] == (
        "(Resolução Administrativa n. 01, de 12\nde fevereiro de 2001 - DOE de 15/02/2001)"
    )
    (caminho,) = conexao.execute(
        "SELECT caminho_txt FROM versao_enunciado WHERE external_id = 'TRT15:SUMULA:3'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == (
        "OUTRO TÍTULO. Texto inventado três, da Lei de\n"
        "2001 - linha que começa com ano e não é rótulo."
    )
    segunda = fonte.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_rotulo_fora_da_sequencia_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas[1][1] = "4 - TÍTULO PULADO. Texto. (Resolução)"
    with pytest.raises(fonte.FonteInvalida, match="fora da sequência"):
        fonte.coletar(conexao, pasta, cliente, HOJE)


def test_pagina_sem_numero_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas[1][0] = "x"
    with pytest.raises(fonte.FonteInvalida, match="página 2"):
        fonte.coletar(conexao, pasta, cliente, HOJE)
