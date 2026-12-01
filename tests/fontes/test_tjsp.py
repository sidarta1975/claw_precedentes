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
from claw_precedentes.fontes import tjsp_iac, tjsp_irdr, tjsp_sumulas
from claw_precedentes.fontes import tjsp_temas as temas
from claw_precedentes.vocabulario import converter_especie
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjsp"
HOJE = date(2026, 12, 1)
BASE = "https://www.tjsp.jus.br/NugepNac/"


def _ler(nome: str) -> str:
    return (FIXTURES / nome).read_text(encoding="utf-8")


def _detalhe(caminho: str, codigo: int) -> str:
    return f"{BASE}{caminho}/DetalheTema?codigoNoticia={codigo}&pagina=1"


class Site:
    def __init__(self) -> None:
        self.paginas: dict[str, str] = {
            tjsp_irdr.CONFIG.url_lista: _ler("lista_irdr.html"),
            tjsp_iac.CONFIG.url_lista: _ler("lista_iac.html"),
            _detalhe("Irdr", 101): _ler("detalhe_101.html"),
            _detalhe("Irdr", 102): _ler("detalhe_102.html"),
            _detalhe("Irdr", 104): _ler("detalhe_104.html"),
            _detalhe("Iac", 201): _ler("detalhe_201.html"),
        }
        self.pdf: list[list[str]] = json.loads(_ler("sumulas_paginas.json"))
        self.desafio = False
        self.pedidos: list[str] = []

    def trocar(self, url: str, antes: str, depois: str) -> None:
        assert antes in self.paginas[url]
        self.paginas[url] = self.paginas[url].replace(antes, depois, 1)

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == tjsp_sumulas.URL_PDF:
            return httpx.Response(
                200, content=gerar_pdf(self.pdf), headers={"content-type": "application/pdf"}
            )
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


def _contar(conexao: sqlite3.Connection, prefixo: str) -> dict[str, int]:
    def um(sql: str) -> int:
        valor: int = conexao.execute(sql, (prefixo + "%",)).fetchone()[0]
        return valor

    return {
        "enunciado": um("SELECT COUNT(*) FROM enunciado WHERE external_id LIKE ?"),
        "versao": um("SELECT COUNT(*) FROM versao_enunciado WHERE external_id LIKE ?"),
        "evento": um("SELECT COUNT(*) FROM evento WHERE external_id LIKE ?"),
    }


def _versao(
    conexao: sqlite3.Connection, pasta: Path, external_id: str
) -> tuple[str, str, dict[str, object]]:
    tipo, caminho, campos = conexao.execute(
        "SELECT texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = ? ORDER BY id DESC",
        (external_id,),
    ).fetchone()
    return tipo, (pasta / caminho).read_bytes().decode("utf-8"), json.loads(campos)


def _coleta(conexao: sqlite3.Connection, external_id: str) -> dict[str, object]:
    dados: dict[str, object] = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados


def test_situacao_do_titulo() -> None:
    assert temas.situacao_do_titulo("Tema 1 – IRDR – X (TRÂNSITO EM JULGADO)") == (
        "TRÂNSITO EM JULGADO"
    )
    assert temas.situacao_do_titulo("Tema 13 – X (TRÂNSITO EM JULGADO))") == "TRÂNSITO EM JULGADO"
    assert temas.situacao_do_titulo("Tema 2 - X (Revisão Tema IRDR 1) - TEMA CANCELADO") == (
        "TEMA CANCELADO"
    )
    assert temas.situacao_do_titulo(
        "Tema 26 - X (TRÂNSITO EM JULGADO) - vide tema 1288 do STJ"
    ) == ("TRÂNSITO EM JULGADO")
    assert temas.situacao_do_titulo("Tema 2 - X (REVISADO TEMA 35 IRDR)") == (
        "REVISADO TEMA 35 IRDR"
    )
    assert temas.situacao_do_titulo("Tema 64 - IRDR - Pendente") == temas.SITUACAO_ADMITIDO


def test_rotulos_de_tese_variantes() -> None:
    def detalhe(*campos: tuple[str, str]) -> temas.Detalhe:
        return temas.Detalhe("Tema 1", campos)

    q = ("Questão submetida a julgamento", "Q")
    assert detalhe(q, ("Tese Firmada", "T")).tipo_e_texto == ("TESE", "T")
    assert detalhe(q, ("Teses firmadas (TJSP)", "T")).tipo_e_texto == ("TESE", "T")
    assert detalhe(
        q, ("Teses firmadas no Tema Repetitivo 996", "R"), ("Teses firmadas no Tema 4 - IRDR", "T")
    ).tipo_e_texto == ("TESE", "T")
    assert detalhe(q, ("Tese firmada no Tema 986 do STJ", "S")).tipo_e_texto == ("QUESTAO", "Q")
    assert detalhe(
        q, ("Tese firmada no Superior Tribunal de Justiça (Tema 1016)", "S")
    ).tipo_e_texto == ("QUESTAO", "Q")
    assert detalhe(("Questão Submetida a julgamento", "Q2")).tipo_e_texto == ("QUESTAO", "Q2")


def test_campos_rotulados() -> None:
    campos = temas.campos_rotulados(
        "<p><strong>A:</strong> um <strong>negrito</strong>.</p><p>continua</p>"
        "<p><strong>B</strong>: dois</p>x<br><strong>C:</strong>três"
    )
    assert campos == (("A", "um negrito.continua"), ("B", "doisx"), ("C", "três"))


def test_irdr_contagens_tese_questao_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjsp_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    assert resultado["tipos_texto"] == {"TESE": 1, "QUESTAO": 2}
    assert _contar(conexao, "TJSP:IRDR") == {"enunciado": 3, "versao": 3, "evento": 3}
    tipo, texto, campos = _versao(conexao, pasta, "TJSP:IRDR:1")
    assert tipo == "TESE"
    assert texto == (
        "Tese inventada um, primeira parte; trecho em negrito no meio.\nSegundo parágrafo da tese."
    )
    rotulos = [c["rotulo"] for c in campos["campos"]]  # type: ignore[attr-defined]
    assert rotulos == [
        "Processo Paradigma",
        "Assunto",
        "Questão submetida a julgamento",
        "Tese firmada",
        "Tese firmada no STJ (Tema 9)",
        "Observação",
    ]
    tipo, texto, _ = _versao(conexao, pasta, "TJSP:IRDR:2")
    assert (tipo, texto) == ("QUESTAO", "“Questão inventada dois, em parágrafo próprio.”")
    tipo, texto, _ = _versao(conexao, pasta, "TJSP:IRDR:4")
    assert (tipo, texto) == ("QUESTAO", "Questão inventada quatro.")
    assert _coleta(conexao, "TJSP:IRDR:1")["situacao_convertida"] == "vigente"
    assert _coleta(conexao, "TJSP:IRDR:2")["situacao_convertida"] == "cancelado"
    assert _coleta(conexao, "TJSP:IRDR:4")["situacao_convertida"] == "afetado"
    segunda = tjsp_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_irdr_pagina_que_nao_confere_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(_detalhe("Irdr", 104), "Tema 4 - IRDR", "Tema 5 - IRDR")
    resultado = tjsp_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert _contar(conexao, "TJSP:IRDR")["enunciado"] == 2


def test_iac(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjsp_iac.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["tipos_texto"] == {"TESE": 1}
    tipo, texto, _ = _versao(conexao, pasta, "TJSP:IAC:1")
    assert (tipo, texto) == ("TESE", "Tese IAC inventada.")
    assert _coleta(conexao, "TJSP:IAC:1")["situacao_convertida"] == "vigente"


def test_sumulas_pdf(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    resultado = tjsp_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    assert resultado["atualizacao_documento"] == "(Atualizada em 01/12/2026)"
    assert resultado["contagens"]["sem_texto"] == 1
    _, texto, campos = _versao(conexao, pasta, "TJSP:SUMULA:1")
    assert texto == "Enunciado inventado um, com\nsegunda linha (art. 1º da Lei Inventada)."
    assert campos["pagina_pdf"] == 1
    _, cinco, _ = _versao(conexao, pasta, "TJSP:SUMULA:5")
    assert cinco == "Enunciado inventado cinco."
    _, quatro, _ = _versao(conexao, pasta, "TJSP:SUMULA:4")
    assert quatro == "Enunciado inventado quatro."
    assert _coleta(conexao, "TJSP:SUMULA:2")["situacao_convertida"] == "cancelado"
    assert _coleta(conexao, "TJSP:SUMULA:1")["situacao_convertida"] == "vigente"
    assert sum(u == tjsp_sumulas.URL_PDF for u in site.pedidos) == 1
    segunda = tjsp_sumulas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_sumulas_pdf_texto_solto_no_comeco_da_pagina_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pdf[1].insert(5, "continuação sem rótulo")
    with pytest.raises(tjsp_sumulas.FonteInvalida, match="página 2"):
        tjsp_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao, "TJSP")["enunciado"] == 0


def test_desafio_pula_as_fontes(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    for fonte in (tjsp_sumulas, tjsp_irdr, tjsp_iac):
        with pytest.raises(AcessoBloqueado):
            fonte.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao, "TJSP")["enunciado"] == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    assert tjsp_irdr.inspecionar(cliente)["ausentes"] == [3]
    assert tjsp_sumulas.inspecionar(cliente)["sumulas"] == 4
    assert _contar(conexao, "TJSP")["enunciado"] == 0


def test_conversao_de_especie_tj() -> None:
    assert converter_especie("IRDR", "TJ").precedent_hierarchy == "5_IRDR_TJ"
    assert converter_especie("IAC", "TJ").precedent_hierarchy == "5_IAC_TJ"
    sumula = converter_especie("SUMULA", "TJ")
    assert sumula.precedent_hierarchy is None
    assert sumula.motivo == "nível inexistente na escala do pandora_96"
