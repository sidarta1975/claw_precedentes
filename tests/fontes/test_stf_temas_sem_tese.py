import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from claw_precedentes import registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import stf_temas_sem_tese as fonte

MODELO = (Path(__file__).parents[1] / "fixtures" / "stf" / "tema.html").read_text(encoding="utf-8")


class Site:
    def __init__(self) -> None:
        self.quebrado: set[int] = set()

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if "tema.asp?num=" in url:
            numero = int(url.rsplit("=", 1)[1])
            pagina = MODELO.replace("NUMERO", str(numero))
            if numero in self.quebrado:
                pagina = "<html><body>sem tema</body></html>"
            return httpx.Response(
                200, content=pagina.encode("utf-8"), headers={"content-type": "text/html"}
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
    registro.registrar_saltos(
        conexao, "STF", "TEMA_RG", {1, 4}, "tema sem tese", "2026-12-01", "teste"
    )
    conexao.commit()
    site = Site()
    config = Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    cliente = ClienteHttp(
        config, transporte=httpx.MockTransport(site.responder), dormir=lambda _: None
    )
    yield conexao, tmp_path, site, cliente
    cliente.fechar()
    conexao.close()


def test_temas_sem_tese(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    assert [n for n, _ in fonte.numeros_sem_tese(conexao)] == [2, 3]
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["temas_lidos"] == 2
    assert resultado["contagens"]["ligacoes_novas"] == 2
    caminho, tipo, campos = conexao.execute(
        "SELECT caminho_txt, texto_tipo, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'STF:TEMA_RG:2'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == "Questão inventada do tema 2."
    assert tipo == "QUESTAO"
    dados = json.loads(campos)
    assert dados["campos"]["Situação:"] == "Mérito pendente"
    assert dados["titulo"] == "Título inventado."
    assert conexao.execute("SELECT COUNT(*) FROM salto_numeracao").fetchone()[0] == 2
    segunda = fonte.coletar(conexao, pasta, cliente)
    for chave in ("enunciados_novos", "versoes_novas", "ligacoes_novas"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_pagina_sem_tema_vira_falta(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.quebrado = {3}
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert list(resultado["faltas"]) == [3]
    assert resultado["contagens"]["temas_lidos"] == 1
