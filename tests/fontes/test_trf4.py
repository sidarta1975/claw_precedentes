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
from claw_precedentes.fontes import trf4_iac, trf4_irdr, trf4_sumulas
from claw_precedentes.vocabulario import converter_especie

FIXTURES = Path(__file__).parents[1] / "fixtures" / "trf4"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.paginas = {
            trf4_sumulas.URL_PAGINA: (FIXTURES / "sumulas.html").read_text(encoding="utf-8"),
            trf4_irdr.CONFIG.url_lista: (FIXTURES / "irdr.html").read_text(encoding="utf-8"),
            trf4_iac.CONFIG.url_lista: (FIXTURES / "iac.html").read_text(encoding="utf-8"),
        }
        self.desafio = False

    def trocar(self, url: str, antes: str, depois: str) -> None:
        assert antes in self.paginas[url]
        self.paginas[url] = self.paginas[url].replace(antes, depois, 1)

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url in self.paginas:
            return httpx.Response(
                200,
                content=self.paginas[url].encode("latin-1"),
                headers={"content-type": "text/html; charset=iso-8859-1"},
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


def test_sumulas(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    assert _quantos(conexao, "TRF4:SUMULA") == 3
    _, texto, campos = _versao(conexao, pasta, "TRF4:SUMULA:4")
    assert texto == "Verbete inventado quatro."
    assert campos["publicacao"] == ["D.J.E.N. de 05/05/2022"]
    assert campos["precedentes"] == [
        {
            "texto": "1.pdf",
            "url": "https://www.trf4.jus.br/trf4/jurisprudencia/sumulas/sumula_4/1.pdf",
        },
        {
            "texto": "Clique aqui",
            "url": "https://www.trf4.jus.br/trf4/jurisprudencia/sumulas/sumula_4/s4.zip",
        },
    ]
    _, dois, _ = _versao(conexao, pasta, "TRF4:SUMULA:2")
    assert dois == "Verbete\xa0inventado dois."
    assert _convertida(conexao, "TRF4:SUMULA:2") == "cancelado"
    assert _convertida(conexao, "TRF4:SUMULA:1") == "alterado"
    assert _convertida(conexao, "TRF4:SUMULA:4") == "vigente"
    segunda = trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_irdr_e_iac(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["tipos_texto"] == {"TESE": 1, "QUESTAO": 1}
    tipo, texto, campos = _versao(conexao, pasta, "TRF4:IRDR:1")
    assert (tipo, texto) == ("TESE", "Tese inventada um.")
    rotulos = [c["rotulo"] for c in campos["campos"]]  # type: ignore[attr-defined]
    assert "Processo IRDR:" in rotulos
    assert "Datas: Julgamento" in rotulos
    tipo, texto, _ = _versao(conexao, pasta, "TRF4:IRDR:3")
    assert (tipo, texto) == ("QUESTAO", "Controvérsia inventada três.")
    assert _convertida(conexao, "TRF4:IRDR:1") == "vigente"
    assert _convertida(conexao, "TRF4:IRDR:3") == "afetado"
    segunda = trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0
    trf4_iac.coletar(conexao, pasta, cliente, HOJE)
    assert _convertida(conexao, "TRF4:IAC:1") == "suspenso"


def test_tabela_fora_do_padrao_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(trf4_irdr.CONFIG.url_lista, '<td colspan="4">3</td>', '<td colspan="4">x</td>')
    resultado = trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert _quantos(conexao, "TRF4:IRDR") == 1


def test_pagina_sem_sumulas_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas[trf4_sumulas.URL_PAGINA] = '<div id="divConteudo">nada</div>'
    with pytest.raises(trf4_sumulas.FonteInvalida):
        trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_pula_as_fontes(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    for fonte in (trf4_sumulas, trf4_irdr, trf4_iac):
        with pytest.raises(AcessoBloqueado):
            fonte.coletar(conexao, pasta, cliente, HOJE)
    assert _quantos(conexao, "TRF4") == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    assert trf4_sumulas.inspecionar(cliente)["ausentes"] == [3]
    assert trf4_irdr.inspecionar(cliente)["ausentes"] == [2]
    assert _quantos(conexao, "TRF4") == 0


def test_conversao_de_especie_trf() -> None:
    assert converter_especie("IRDR", "TRF").precedent_hierarchy == "5_IRDR_TRF"
    sumula = converter_especie("SUMULA", "TRF")
    assert sumula.precedent_hierarchy is None
    assert sumula.motivo == "nível inexistente na escala do pandora_96"
