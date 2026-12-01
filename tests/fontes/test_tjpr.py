import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import tjpr_irdr

PAGINA = (Path(__file__).parents[1] / "fixtures" / "tjpr" / "irdr.html").read_text(encoding="utf-8")
HOJE = date(2026, 12, 1)


def _responder(pedido: httpx.Request) -> httpx.Response:
    if str(pedido.url) == tjpr_irdr.URL_PAGINA:
        return httpx.Response(200, text=PAGINA)
    return httpx.Response(404)


@pytest.fixture
def ambiente(tmp_path: Path) -> Iterator[tuple[sqlite3.Connection, Path, ClienteHttp]]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    config = Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    cliente = ClienteHttp(config, transporte=httpx.MockTransport(_responder), dormir=lambda _: None)
    yield conexao, tmp_path, cliente
    cliente.fechar()
    conexao.close()


def test_regra_tjpr_v1() -> None:
    itens = tjpr_irdr.ler_pagina(PAGINA)
    assert [i.numero for i in itens] == [1, 2, 4]
    assert itens[0].situacao == "TRANSITADO EM JULGADO"
    assert itens[0].tipo_e_texto == (
        "TESE",
        "a) Primeira parte inventada;\nb) segunda parte inventada.",
    )
    assert itens[1].tipo_e_texto == ("QUESTAO", "Questão inventada dois.")
    assert itens[2].tipo_e_texto == ("", "")
    assert itens[2].campo("decis") == '"Decisão inventada."'
    assert itens[1].bloco[-1] == "NPU: 0000002-00.2019.8.16.0000"


def test_coleta(ambiente: tuple[sqlite3.Connection, Path, ClienteHttp]) -> None:
    conexao, pasta, cliente = ambiente
    resultado = tjpr_irdr.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [3]
    assert resultado["contagens"]["sem_texto"] == 1
    campos = json.loads(
        conexao.execute(
            "SELECT campos_fonte_json FROM versao_enunciado WHERE external_id = 'TJPR:IRDR:1'"
        ).fetchone()[0]
    )
    assert campos["metodo_texto"] == "html_v1+tjpr_v1"
    assert campos["bloco"][0] == "IRDR 1 - TRANSITADO EM JULGADO"
    segunda = tjpr_irdr.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0
