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
from claw_precedentes.fontes import trf6_iac, trf6_irdr, trf6_temas

FIXTURES = Path(__file__).parents[1] / "fixtures" / "trf6"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "nugepnac.html").read_text(encoding="utf-8")
        self.desafio = False

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == trf6_temas.URL_PAGINA:
            return httpx.Response(
                200,
                content=self.pagina.encode("utf-8"),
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


def test_irdr_pelo_numero_do_processo(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trf6_irdr.coletar(conexao, pasta, cliente)
    assert resultado["tipos_texto"] == {"TESE": 1, "QUESTAO": 1}
    assert resultado["saltos_novos"] == []
    tipo, texto, campos = _versao(conexao, pasta, "TRF6:IRDR:10000011120224060000")
    assert (tipo, texto) == ("TESE", "Tese inventada um.\xa0\nSegunda linha.")
    assert campos["processo"] == "1000001-11.2022.4.06.0000"
    # zero à esquerda sai pela normalização do contrato; o processo literal fica nos campos
    tipo, texto, campos = _versao(conexao, pasta, "TRF6:IRDR:9000022220214010000")
    assert (tipo, texto) == ("QUESTAO", "Controvérsia inventada dois.")
    assert campos["processo"] == "0900002-22.2021.4.01.0000"
    assert _convertida(conexao, "TRF6:IRDR:10000011120224060000") == "vigente"
    assert _convertida(conexao, "TRF6:IRDR:9000022220214010000") == "afetado"
    segunda = trf6_irdr.coletar(conexao, pasta, cliente)
    for chave in ("enunciados_novos", "versoes_novas", "mudancas_situacao", "itens_com_erro"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_iac_pelo_numero_oficial(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = trf6_iac.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["maior_numero"] == 3
    tipo, texto, campos = _versao(conexao, pasta, "TRF6:IAC:1")
    assert (tipo, texto) == ("TESE", "Tese inventada três com itálico.")
    assert campos["processo"] == "6000003-\n33.2024.4.06.0000"
    assert campos["numero_oficial"] == 1
    tipo, texto, campos = _versao(conexao, pasta, "TRF6:IAC:3")
    assert (tipo, texto) == ("QUESTAO", "Questão inventada quatro.")
    assert campos["processo"] == "60000044420264060000"
    assert _convertida(conexao, "TRF6:IAC:3") == "afetado"
    assert _quantos(conexao, "TRF6:IRDR") == 0
    segunda = trf6_iac.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "ligacoes_novas"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_numeracao_oficial_nova_gera_ligacao(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    iac = site.pagina.index("Número do IAC")
    antes = site.pagina[:iac]
    depois = site.pagina[iac:]
    site.pagina = antes + depois.replace("IAC/TRF6 n.03<br><br>Proc.", "", 1).replace(
        "IAC/TRF6 n.01<br><br>Proc. ", "", 1
    )
    trf6_iac.coletar(conexao, pasta, cliente, HOJE)
    assert _quantos(conexao, "TRF6:IAC:60000044420264060000") == 1
    site.pagina = antes + depois
    resultado = trf6_iac.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["ligacoes_novas"] == 2
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'LIGACAO'"
            " AND external_id = 'TRF6:IAC:3'"
        ).fetchone()[0]
    )
    assert dados["identificador_anterior"] == "TRF6:IAC:60000044420264060000"
    terceira = trf6_iac.coletar(conexao, pasta, cliente, HOJE)
    assert terceira["contagens"].get("ligacoes_novas", 0) == 0


def test_linha_sem_numero_oficial_em_tabela_numerada(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("IAC/TRF6 n.03<br><br>Proc.", "", 1)
    resultado = trf6_iac.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert _quantos(conexao, "TRF6:IAC") == 1


def test_linha_fora_do_padrao_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("1000001-11.2022.4.06.0000", "sem número", 1)
    resultado = trf6_irdr.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert _quantos(conexao, "TRF6:IRDR") == 1


def test_tabela_ausente_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("Número do IAC", "Número", 1)
    with pytest.raises(trf6_temas.FonteInvalida):
        trf6_iac.coletar(conexao, pasta, cliente)


def test_cabecalho_mudado_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = site.pagina.replace("<td>Último andamento</td>", "<td>Situação</td>", 1)
    with pytest.raises(trf6_temas.FonteInvalida):
        trf6_irdr.coletar(conexao, pasta, cliente)


def test_desafio_pula(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        trf6_irdr.coletar(conexao, pasta, cliente)
    assert _quantos(conexao, "TRF6") == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    assert trf6_irdr.inspecionar(cliente)["incidentes"] == 2
    assert trf6_iac.inspecionar(cliente)["incidentes"] == 2
    assert _quantos(conexao, "TRF6") == 0
