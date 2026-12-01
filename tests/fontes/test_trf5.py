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
from claw_precedentes.extracao_pdf import textos_das_paginas
from claw_precedentes.fontes import trf5_iac, trf5_irdr, trf5_temas
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf

FIXTURES = Path(__file__).parents[1] / "fixtures" / "trf5"
HOJE = date(2026, 12, 1)
PAGINAS: dict[str, list[list[str]]] = json.loads(
    (FIXTURES / "paginas.json").read_text(encoding="utf-8")
)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "pagina.html").read_text(encoding="utf-8")
        self.paginas = {k: [list(p) for p in v] for k, v in PAGINAS.items()}
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == trf5_temas.URL_PAGINA:
            return httpx.Response(
                200, content=self.pagina.encode("utf-8"), headers={"content-type": "text/html"}
            )
        for especie, marca in (("IRDR", "IRDRs"), ("IAC", "IAC__")):
            if url.endswith(".PDF") and marca in url:
                return httpx.Response(200, content=gerar_pdf(self.paginas[especie]))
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


def test_leitura_trf5_v1() -> None:
    paginas = textos_das_paginas(gerar_pdf(PAGINAS["IRDR"]))
    itens = trf5_temas.ler_pdf(paginas, trf5_irdr.CONFIG)
    assert [i.processo for i in itens] == [
        "0800001-11.2015.4.05.8300",
        "0800002-22.2016.4.05.0000",
        "0800003-33.2016.4.05.0000",
        "0800003-33.2016.4.05.0000",
        "0000004.44.2025.4.05.0000",
    ]
    primeiro = itens[0]
    assert primeiro.tipo_e_texto == (
        "TESE",
        "Tese inventada um, que continua\nna linha seguinte.",
    )
    assert primeiro.campo("questao") == "Questão inventada um, primeira linha\ne segunda linha."
    assert primeiro.datas == [
        "Data da suscitação 22/07/2015",
        "Data do trânsito em julgado 08/11/2021",
    ]
    segundo = itens[1]
    assert segundo.tipo_e_texto == ("QUESTAO", "Questão inventada dois que atravessa\na página.")
    assert segundo.datas[-1] == "Data da decisão de não conhecimento do IRDR 05/09/2018"
    terceiro = itens[2]
    assert terceiro.campo("anotacoes") == "Anotação inventada."
    assert terceiro.datas == ["Data da inadmissão"]
    assert all(i.erro is None for i in itens)


def test_irdr_pelo_processo(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trf5_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["atualizacao_documento"] == "23/10/2026"
    assert resultado["saltos_novos"] == []
    assert resultado["contagens"]["itens_lidos"] == 4
    assert resultado["contagens"]["itens_com_erro"] == 1  # processo repetido no PDF
    tipo, texto, campos = _versao(conexao, pasta, "TRF5:IRDR:8000011120154058300")
    assert (tipo, texto) == ("TESE", "Tese inventada um, que continua\nna linha seguinte.")
    assert campos["processo"] == "0800001-11.2015.4.05.8300"
    assert _convertida(conexao, "TRF5:IRDR:8000011120154058300") == "afetado"
    assert _versao(conexao, pasta, "TRF5:IRDR:44420254050000")[0] == "QUESTAO"
    dup = conexao.execute(
        "SELECT dados_json FROM evento WHERE tipo_evento = 'DUPLICIDADE'"
    ).fetchone()[0]
    assert "INADMITIDO" in dup
    segunda = trf5_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "mudancas_situacao", "eventos_erro_novos"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_iac_pelo_numero_oficial(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trf5_iac.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["contagens"]["sem_texto"] == 1
    tipo, texto, campos = _versao(conexao, pasta, "TRF5:IAC:1")
    assert (tipo, texto) == ("TESE", "Tese inventada do IAC um.")
    assert campos["processo_paradigma"] == "0800010-47.2018.4.05.8300"
    assert campos["datas"] == ["Admissão  01/08/2019", "Julgamento  29/01/2020"]
    assert _convertida(conexao, "TRF5:IAC:1") == "vigente"
    assert _quantos(conexao, "TRF5:IAC:3") == 1


def test_linha_fora_de_rotulo_rejeita_o_item(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas["IAC"][1].insert(5, "Linha solta inventada")
    resultado = trf5_iac.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert _quantos(conexao, "TRF5:IAC:1") == 0


def test_pagina_sem_cabecalho_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.paginas["IRDR"][2][0] = "OUTRO CABEÇALHO"
    with pytest.raises(trf5_temas.FonteInvalida):
        trf5_irdr.coletar(conexao, pasta, cliente, HOJE)


def test_link_do_pdf_ausente_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("quantitativo_de_IAC", "outro", 1)
    with pytest.raises(trf5_temas.FonteInvalida):
        trf5_iac.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_pula(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        trf5_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert _quantos(conexao, "TRF5") == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = trf5_irdr.inspecionar(cliente)
    assert relatorio["itens"] == 5
    assert relatorio["repetidos"] == ["08000033320164050000"]
    assert _quantos(conexao, "TRF5") == 0
