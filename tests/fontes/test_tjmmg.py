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
from claw_precedentes.fontes import tjmmg_sumulas, tru_teses

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjmmg"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "sumulas.html").read_text(encoding="utf-8")

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        if str(pedido.url) == tjmmg_sumulas.CONFIG.url:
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


def test_sumulas_tjmmg(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tjmmg_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    linhas = {
        r[0]: (r[1], r[2], json.loads(r[3]))
        for r in conexao.execute(
            "SELECT external_id, texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        )
    }
    tipo, caminho, campos = linhas["TJMMG:SUMULA:3"]
    assert tipo == "ENUNCIADO"
    assert (pasta / caminho).read_text(encoding="utf-8") == "Verbete inventado três."
    assert campos["depois_do_texto"] == [
        "Referência legislativa: artigo inventado",
        "(Súmula 3 aprovada)",
    ]
    _, caminho, campos = linhas["TJMMG:SUMULA:1"]
    assert (pasta / caminho).read_text(encoding="utf-8") == "Verbete inventado um."
    assert "© Tribunal inventado" not in json.dumps(campos, ensure_ascii=False)
    segunda = tjmmg_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert segunda["contagens"].get("versoes_novas", 0) == 0


def test_sem_sumulas_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.pagina = '<div class="entry-content"><p>nada</p></div>'
    with pytest.raises(tru_teses.FonteInvalida):
        tjmmg_sumulas.coletar(conexao, pasta, cliente, HOJE)
