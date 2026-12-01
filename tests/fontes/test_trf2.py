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
from claw_precedentes.fontes import trf2_paginas_sumulas, trf2_sumulas, tru2_sumulas
from claw_precedentes.vocabulario import converter_especie

FIXTURES = Path(__file__).parents[1] / "fixtures" / "trf2"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.paginas = {
            trf2_sumulas.CONFIG.url: (FIXTURES / "sumulas_trf2.html").read_text(encoding="utf-8"),
            tru2_sumulas.CONFIG.url: (FIXTURES / "sumulas_tru2.html").read_text(encoding="utf-8"),
        }
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url in self.paginas:
            return httpx.Response(
                200,
                content=self.paginas[url].encode("utf-8"),
                headers={"content-type": "text/html; charset=UTF-8"},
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


def _versao(
    conexao: sqlite3.Connection, pasta: Path, external_id: str
) -> tuple[str, dict[str, object]]:
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = ? ORDER BY id DESC",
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


def _quantos(conexao: sqlite3.Connection, prefixo: str) -> int:
    valor: int = conexao.execute(
        "SELECT COUNT(*) FROM enunciado WHERE external_id LIKE ?", (prefixo + "%",)
    ).fetchone()[0]
    return valor


def test_sumulas_trf2(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trf2_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    texto, campos = _versao(conexao, pasta, "TRF2:SUMULA:2")
    assert texto == "Texto inventado dois, em\nduas linhas."
    assert campos["notas"] == [
        "OBSERVAÇÃO: Enunciado alterado pela Súmula nº 4, conforme decisão inventada."
    ]
    assert _convertida(conexao, "TRF2:SUMULA:2") == "alterado"
    assert _convertida(conexao, "TRF2:SUMULA:4") == "vigente"
    assert _convertida(conexao, "TRF2:SUMULA:1") == "cancelado"
    assert _quantos(conexao, "TRF2:SUMULA") == 3  # rodapé com negrito não vira súmula
    segunda = trf2_sumulas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_sumulas_tru2_marcas_de_situacao(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tru2_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [1]
    assert resultado["contagens"]["sem_texto"] == 1
    texto, _ = _versao(conexao, pasta, "TRU2:SUMULA:5")
    assert texto == (
        "“Verbete inventado cinco.” (PEDIDO INVENTADO Nº 1/RJ).\xa0(Disponibilizada em 21/09/2026)."
    )
    assert _convertida(conexao, "TRU2:SUMULA:5") == "vigente"
    texto, campos = _versao(conexao, pasta, "TRU2:SUMULA:4")
    assert texto.startswith("“Verbete inventado quatro.”")
    assert campos["marca_situacao"] == "CANCELADA"
    assert _convertida(conexao, "TRU2:SUMULA:4") == "cancelado"
    texto, _ = _versao(conexao, pasta, "TRU2:SUMULA:2")
    assert texto == "Verbete inventado dois. Precedente: processo inventado."
    assert _convertida(conexao, "TRU2:SUMULA:2") == "cancelado"
    assert _convertida(conexao, "TRU2:SUMULA:3") == "cancelado"
    assert (
        conexao.execute(
            "SELECT COUNT(*) FROM versao_enunciado WHERE external_id = 'TRU2:SUMULA:3'"
        ).fetchone()[0]
        == 0
    )


def test_pagina_sem_sumulas_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas[trf2_sumulas.CONFIG.url] = "<html><body><p>nada</p></body></html>"
    with pytest.raises(trf2_paginas_sumulas.FonteInvalida):
        trf2_sumulas.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_pula(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    for fonte in (trf2_sumulas, tru2_sumulas):
        with pytest.raises(AcessoBloqueado):
            fonte.coletar(conexao, pasta, cliente, HOJE)
    assert _quantos(conexao, "TR") == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    assert trf2_sumulas.inspecionar(cliente)["ausentes"] == [3]
    assert tru2_sumulas.inspecionar(cliente)["ausentes"] == [1]
    assert _quantos(conexao, "TR") == 0


def test_conversao_de_especie_tru() -> None:
    assert converter_especie("SUMULA", "TRU").precedent_hierarchy == "10_Sumula_TRU"
