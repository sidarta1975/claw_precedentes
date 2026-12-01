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
from claw_precedentes.fontes import tru5_teses, tru6_teses, tru_teses
from claw_precedentes.vocabulario import converter_especie

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tru"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.paginas = {
            tru5_teses.CONFIG.url: (FIXTURES / "tru5_teses.html").read_text(encoding="utf-8"),
            tru6_teses.CONFIG.url: (FIXTURES / "tru6_teses.html").read_text(encoding="utf-8"),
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


def _quantos(conexao: sqlite3.Connection, prefixo: str) -> int:
    valor: int = conexao.execute(
        "SELECT COUNT(*) FROM enunciado WHERE external_id LIKE ?", (prefixo + "%",)
    ).fetchone()[0]
    return valor


def test_tru5_pelo_processo(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tru5_teses.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == []
    assert resultado["contagens"]["itens_lidos"] == 2
    assert resultado["contagens"]["itens_com_erro"] == 2  # bloco vazio e processo repetido
    tipo, texto, campos = _versao(conexao, pasta, "TRU5:TESE:11120244058300")
    assert (tipo, texto) == ("TESE", "“Tese inventada um, revista.”")
    assert campos["sessao"] == "2ª Sessão (31/08/2026)"
    _, texto, campos = _versao(conexao, pasta, "TRU5:TESE:22220244058300")
    assert texto == '"Tese inventada dois".'
    assert campos["processo"] == "0000002-22.2024.4.05.8300 (PJE 2X), 0000009-99.2024.4.05.8300"
    assert campos["relator"] == "Juíza Federal Inventada"
    assert _convertida(conexao, "TRU5:TESE:11120244058300") == "vigente"
    tipos = {
        r[0]
        for r in conexao.execute(
            "SELECT tipo_evento FROM evento WHERE tipo_evento IN ('DUPLICIDADE', 'QUEBRA_COLETA')"
        )
    }
    assert tipos == {"DUPLICIDADE", "QUEBRA_COLETA"}
    segunda = tru5_teses.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "mudancas_situacao", "eventos_erro_novos"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_tru6_numeradas_e_suspensa(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tru6_teses.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    _, texto, campos = _versao(conexao, pasta, "TRU6:TESE:1")
    assert texto == "Tese inventada um. (Processo: 0000001-11.2015.4.01.3800)"
    assert str(campos["inteiro_teor"]).endswith("Acordao-1.pdf")
    _, texto, campos = _versao(conexao, pasta, "TRU6:TESE:2")
    assert texto == (
        "Tese inventada dois, primeira parte.\nSegunda parte.(Processo 0000002-22.2016.4.01.3800)."
    )
    assert campos["marca_situacao"] == "Suspensa até o julgamento do Tema 1 pelo STJ."
    assert _convertida(conexao, "TRU6:TESE:2") == "suspenso"
    assert _convertida(conexao, "TRU6:TESE:4") == "vigente"
    assert _quantos(conexao, "TRU6:TESE") == 3


def test_tru6_sem_secao_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas[tru6_teses.CONFIG.url] = "<html><body><p>nada</p></body></html>"
    with pytest.raises(tru_teses.FonteInvalida):
        tru6_teses.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_pula(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    for fonte in (tru5_teses, tru6_teses):
        with pytest.raises(AcessoBloqueado):
            fonte.coletar(conexao, pasta, cliente, HOJE)
    assert _quantos(conexao, "TRU") == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    assert tru5_teses.inspecionar(cliente)["repetidas"] == ["00000011120244058300"]
    assert tru6_teses.inspecionar(cliente)["teses"] == 3
    assert _quantos(conexao, "TRU") == 0


def test_conversao_de_especie_tese_tru() -> None:
    conversao = converter_especie("TESE", "TRU")
    assert conversao.legal_case_type == "tese"
    assert conversao.precedent_hierarchy is None
