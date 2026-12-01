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
from claw_precedentes.fontes import tjdft_iac, tjdft_irdr, tjdft_temas

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjdft"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.paginas = {
            tjdft_irdr.CONFIG.url: (FIXTURES / "irdrs.html").read_text(encoding="utf-8"),
            tjdft_iac.CONFIG.url: (FIXTURES / "iacs.html").read_text(encoding="utf-8"),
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
                headers={"content-type": "text/html"},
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
) -> tuple[str, str, dict[str, object]]:
    tipo, caminho, campos = conexao.execute(
        "SELECT texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = ? ORDER BY id DESC",
        (external_id,),
    ).fetchone()
    return tipo, (pasta / caminho).read_bytes().decode("utf-8"), json.loads(campos)


def _convertida(conexao: sqlite3.Connection, external_id: str) -> object:
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados["situacao_convertida"]


def test_irdr_tjdft_v1(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjdft_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["tipos_texto"] == {"TESE": 1, "QUESTAO": 1}
    tipo, texto, campos = _versao(conexao, pasta, "TJDFT:IRDR:1")
    assert tipo == "TESE"
    assert texto == "a) Primeira parte da tese, que continua.\nb) Segunda parte da tese."
    assert campos["questao"] == "Questão inventada um."
    assert campos["observacoes"] == ["a) Observação um."]
    tipo, texto, campos = _versao(conexao, pasta, "TJDFT:IRDR:3")
    assert (tipo, texto) == ("QUESTAO", "Questão inventada três.")
    assert campos["tabela"] == {"Tema:": "IRDR 3", "Situação:": "Suspenso"}
    assert _convertida(conexao, "TJDFT:IRDR:3") == "suspenso"
    assert _convertida(conexao, "TJDFT:IRDR:1") == "vigente"
    segunda = tjdft_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_iac_numero_pela_tabela(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjdft_iac.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [1]
    tipo, texto, _ = _versao(conexao, pasta, "TJDFT:IAC:2")
    assert (tipo, texto) == ("TESE", "Tese inventada do IAC.")
    assert _convertida(conexao, "TJDFT:IAC:2") == "vigente"


def test_sem_titulos_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas[tjdft_irdr.CONFIG.url] = "<html><body><h2>Outro</h2></body></html>"
    with pytest.raises(tjdft_temas.FonteInvalida):
        tjdft_irdr.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_e_inspecionar(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    assert tjdft_irdr.inspecionar(cliente)["numeros"] == [3, 1]
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        tjdft_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 0


def test_sumulas_tjdft(ambiente: Ambiente, tmp_path: Path) -> None:
    from claw_precedentes.fontes import tjdft_sumulas

    conexao, pasta, site, cliente = ambiente
    site.paginas[tjdft_sumulas.CONFIG.url] = (FIXTURES / "sumulas.html").read_text(encoding="utf-8")
    resultado = tjdft_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    _, texto, campos = _versao(conexao, pasta, "TJDFT:SUMULA:1")
    assert texto == "Texto inventado um."
    assert campos["marca_situacao"] == "alterada - vd. súmula 3"
    assert campos["notas"] == [
        "Observação: Súmula registrada sob o número 3; alterada por decisão inventada."
    ]
    assert _convertida(conexao, "TJDFT:SUMULA:1") == "alterado"
    assert _convertida(conexao, "TJDFT:SUMULA:3") == "vigente"
    assert _convertida(conexao, "TJDFT:SUMULA:4") == "cancelado"
