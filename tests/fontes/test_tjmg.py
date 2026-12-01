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
from claw_precedentes.fontes import tjmg_sumulas as fonte
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tjmg"
HOJE = date(2026, 12, 1)
URL_PDF = "https://www.tjmg.jus.br/data/files/00/00/Todos%20os%20enunciados%20-%20ate%203.pdf"
PAGINAS: list[list[str]] = json.loads((FIXTURES / "paginas.json").read_text(encoding="utf-8"))


def _responder(pedido: httpx.Request) -> httpx.Response:
    url = str(pedido.url)
    if url == fonte.URL_PAGINA:
        return httpx.Response(200, text=(FIXTURES / "lista.html").read_text(encoding="utf-8"))
    if url == URL_PDF:
        return httpx.Response(200, content=gerar_pdf(PAGINAS))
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


def test_coleta(ambiente: tuple[sqlite3.Connection, Path, ClienteHttp]) -> None:
    conexao, pasta, cliente = ambiente
    resultado = fonte.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["saltos_novos"] == [2]
    assert resultado["situacao"] == {"CANCELADO": 1, fonte.SITUACAO_SEM_MARCA: 1}
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TJMG:SUMULA:1'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == "Texto inventado um,\nem duas linhas."
    assert json.loads(campos)["detalhes"].startswith("Órgão Julgador\nÓrgão Especial inventado.")
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TJMG:SUMULA:3'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == "Texto inventado três."
    assert json.loads(campos)["detalhes"].endswith("Processo inventado, continuação.")
    convertida = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = 'TJMG:SUMULA:1'"
            " AND tipo_evento = 'COLETA'"
        ).fetchone()[0]
    )["situacao_convertida"]
    assert convertida == "cancelado"
    segunda = fonte.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_enunciado_sem_orgao_julgador_vira_quebra() -> None:
    paginas = ["x", "1\nENUNCIADO 1\nTexto sem fim."]
    sumulas, rejeitados = fonte.ler_pdf(paginas)
    assert sumulas == []
    assert rejeitados == [(1, "enunciado sem a linha 'Órgão Julgador'")]
