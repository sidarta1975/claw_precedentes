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
from claw_precedentes.fontes import tabela_sumulas, tjsc_sumulas

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjsc"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "sumulas.html").read_text(encoding="utf-8")
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == tjsc_sumulas.CONFIG.url:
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


def _texto(conexao: sqlite3.Connection, pasta: Path, external_id: str) -> str:
    caminho = conexao.execute(
        "SELECT caminho_txt FROM versao_enunciado WHERE external_id = ? ORDER BY id DESC",
        (external_id,),
    ).fetchone()[0]
    texto: str = (pasta / caminho).read_bytes().decode("utf-8")
    return texto


def _convertida(conexao: sqlite3.Connection, external_id: str) -> object:
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados["situacao_convertida"]


def test_sumulas_tjsc(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjsc_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    assert resultado["contagens"]["sumulas_lidas"] == 3
    assert (
        _texto(conexao, pasta, "TJSC:SUMULA:4")
        == "Teor inventado quatro,\xa0com espaço inseparável."
    )
    assert _convertida(conexao, "TJSC:SUMULA:2") == "cancelado"
    assert _convertida(conexao, "TJSC:SUMULA:1") == "vigente"
    segunda = tjsc_sumulas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_linha_fora_do_padrao_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("<td>Teor inventado um.</td>", "<td></td>", 1)
    resultado = tjsc_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1


def test_sem_tabela_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = "<html><body><p>nada</p></body></html>"
    with pytest.raises(tabela_sumulas.FonteInvalida):
        tjsc_sumulas.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_e_inspecionar(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    assert tjsc_sumulas.inspecionar(cliente)["ausentes"] == [3]
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        tjsc_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 0


def test_tjms_rotulo_e_corte(ambiente: Ambiente) -> None:
    from claw_precedentes.fontes import tjms_sumulas

    conexao, pasta, site, cliente = ambiente
    pagina = (Path(__file__).parents[1] / "fixtures" / "tjms" / "sumulas.html").read_text(
        encoding="utf-8"
    )
    linhas, rejeitadas = tabela_sumulas.ler_pagina(pagina, tjms_sumulas.CONFIG)
    assert rejeitadas == []
    assert [(x.numero, x.texto) for x in linhas] == [
        (1, "Verbete inventado um."),
        (3, "Verbete inventado três."),
    ]
    assert linhas[0].dados_rotulo == "Julgamento 06/06/1990\nDJMS 08/06/1990, p. 1"
    assert linhas[0].depois_do_texto == "Incidente de Uniformização inventado n. 01/89."
    with pytest.raises(tabela_sumulas.FonteInvalida):  # sem a opção, o rótulo não casa
        tabela_sumulas.ler_pagina(pagina, tjsc_sumulas.CONFIG)
