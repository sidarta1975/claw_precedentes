import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest

from claw_precedentes import registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import trf4_irdr, trf4_sumulas

FIXTURES = Path(__file__).parent / "fixtures" / "trf4"
FONTES = Path(__file__).parents[1] / "src" / "claw_precedentes" / "fontes"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.paginas = {
            trf4_sumulas.URL_PAGINA: (FIXTURES / "sumulas.html").read_text(encoding="utf-8"),
            trf4_irdr.CONFIG.url_lista: (FIXTURES / "irdr.html").read_text(encoding="utf-8"),
        }

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        conteudo = self.paginas.get(str(pedido.url))
        if conteudo is None:
            return httpx.Response(404)
        return httpx.Response(
            200,
            content=conteudo.encode("latin-1"),
            headers={"content-type": "text/html; charset=iso-8859-1"},
        )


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


def _eventos(conexao: sqlite3.Connection, tipo: str) -> list[str]:
    return [
        str(e)
        for (e,) in conexao.execute(
            "SELECT external_id FROM evento WHERE tipo_evento = ? ORDER BY id", (tipo,)
        )
    ]


def test_sumico_e_volta(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    original = site.paginas[trf4_sumulas.URL_PAGINA]
    inicio = original.index("<strong>SÚMULA 2</strong>")
    fim = original.index("<strong>SÚMULA 1</strong>")
    site.paginas[trf4_sumulas.URL_PAGINA] = original[:inicio] + original[fim:]
    trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _eventos(conexao, "DESAPARECIMENTO") == ["TRF4:SUMULA:2"]
    trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _eventos(conexao, "DESAPARECIMENTO") == ["TRF4:SUMULA:2"]
    site.paginas[trf4_sumulas.URL_PAGINA] = original
    trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _eventos(conexao, "REAPARECIMENTO") == ["TRF4:SUMULA:2"]
    trf4_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert len(_eventos(conexao, "REAPARECIMENTO")) == 1


def test_coleta_igual_nao_gera_evento_de_memoria(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    for _ in range(3):
        trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    for tipo in ("DESAPARECIMENTO", "REAPARECIMENTO", "MUDANCA_PAGINA", "QUEBRA_COLETA"):
        assert _eventos(conexao, tipo) == []


def test_mudanca_de_estrutura_sem_queda(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    url = trf4_irdr.CONFIG.url_lista
    site.paginas[url] = site.paginas[url].replace("Ramo Direito:", "Ramo do Direito:")
    trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert len(_eventos(conexao, "MUDANCA_PAGINA")) == 1
    assert _eventos(conexao, "QUEBRA_COLETA") == []


def test_mudanca_de_estrutura_com_queda_suspende(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    versoes = conexao.execute("SELECT COUNT(*) FROM versao_enunciado").fetchone()[0]
    url = trf4_irdr.CONFIG.url_lista
    pagina = site.paginas[url].replace("Ramo Direito:", "Ramo do Direito:")
    segunda_tabela = pagina.index('<table width="99%" class="tabela"', 200)
    pagina = pagina[:segunda_tabela] + "</div></body></html>"
    site.paginas[url] = pagina.replace("Tese inventada um.", "Tese alterada.")
    with pytest.raises(registro.ColetaSuspensa):
        trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert conexao.execute("SELECT COUNT(*) FROM versao_enunciado").fetchone()[0] == versoes
    quebras = conexao.execute(
        "SELECT json_extract(dados_json, '$.suspensao') FROM evento"
        " WHERE tipo_evento = 'QUEBRA_COLETA'"
    ).fetchall()
    assert [tuple(q) for q in quebras] == [(1,)]
    assert _eventos(conexao, "DESAPARECIMENTO") == []
    with pytest.raises(registro.ColetaSuspensa):
        trf4_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert len(_eventos(conexao, "QUEBRA_COLETA")) == 1


def test_toda_fonte_que_grava_confere_estrutura() -> None:
    for modulo in sorted(FONTES.glob("*.py")):
        texto = modulo.read_text(encoding="utf-8")
        if "registrar_versao(" in texto:
            assert "conferir_estrutura(" in texto, modulo.name
