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
from claw_precedentes.fontes import trt4_orientacoes, trt4_sumulas, trt4_teses
from claw_precedentes.vocabulario import converter_especie

FIXTURES = Path(__file__).parents[1] / "fixtures" / "trt4"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.paginas = {
            trt4_sumulas.CONFIG.url: (FIXTURES / "sumulas.html").read_text(encoding="utf-8"),
            trt4_teses.CONFIG.url: (FIXTURES / "teses.html").read_text(encoding="utf-8"),
        }
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url in self.paginas:
            return httpx.Response(200, text=self.paginas[url])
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


def test_ultimo_parentese() -> None:
    assert trt4_orientacoes.ultimo_parentese("(A (x)) (B)") == "(B)"
    assert trt4_orientacoes.ultimo_parentese("sem parêntese") == "sem parêntese"


def test_sumulas(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trt4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    texto, campos = _versao(conexao, pasta, "TRT04:SUMULA:1")
    assert texto == "Texto inventado\xa0um."
    assert campos["titulo"] == "TÍTULO UM."
    assert str(campos["cabecalho_situacao"]).startswith("(Revisada pela Súmula nº 4) (Cancelada")
    assert campos["publicacao"] == [
        "Resolução Administrativa nº 1/2020 Publicada no DEJT inventado."
    ]
    dois, _ = _versao(conexao, pasta, "TRT04:SUMULA:2")
    assert dois == "Texto inventado dois.Segundo parágrafo."
    assert _convertida(conexao, "TRT04:SUMULA:1") == "cancelado"
    assert _convertida(conexao, "TRT04:SUMULA:2") == "vigente"
    assert _convertida(conexao, "TRT04:SUMULA:4") == "vigente"
    segunda = trt4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_teses(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    trt4_teses.coletar(conexao, pasta, cliente, HOJE)
    texto, _ = _versao(conexao, pasta, "TRT04:TESE:1")
    assert texto == "I - Tese inventada um.\nII - Item dois."


def test_bloco_fora_do_padrao_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    url = trt4_sumulas.CONFIG.url
    site.paginas[url] = site.paginas[url].replace("<span>Súmula</span>", "<span>Outra</span>", 1)
    resultado = trt4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1


def test_desafio_e_inspecao(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    assert trt4_sumulas.inspecionar(cliente)["ausentes"] == [3]
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        trt4_teses.coletar(conexao, pasta, cliente, HOJE)
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 0


def test_conversao_de_especie_trt() -> None:
    for especie in ("SUMULA", "TESE"):
        conversao = converter_especie(especie, "TRT")
        assert conversao.precedent_hierarchy is None
        assert conversao.motivo == "nível inexistente na escala do pandora_96"
