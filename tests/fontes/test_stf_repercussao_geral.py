import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import stf_repercussao_geral as rg

FIXTURES = Path(__file__).parents[1] / "fixtures" / "stf"
HOJE = date(2026, 11, 30)


class Site:
    def __init__(self) -> None:
        self.pagina = (FIXTURES / "teses.html").read_text(encoding="utf-8")
        self.listas: dict[str, list[dict[str, str]]] = {
            t: json.loads((FIXTURES / f"rg_{t}.json").read_text(encoding="utf-8"))
            for t in ("com", "sem")
        }
        self.pedidos: list[tuple[str, str, str]] = []

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        corpo = pedido.content.decode()
        self.pedidos.append((pedido.method, url, corpo))
        if pedido.method == "GET" and url == rg.URL_PAGINA:
            return httpx.Response(200, text=self.pagina, headers={"Content-Type": "text/html"})
        if pedido.method == "POST" and url == rg.URL_DADOS:
            tipo = parse_qs(corpo).get("tipo", [""])[0]
            if tipo in self.listas:
                return httpx.Response(
                    200,
                    content=json.dumps(self.listas[tipo], ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json; Charset=UTF-8"},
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


def _contar(conexao: sqlite3.Connection) -> dict[str, int]:
    return {
        t: conexao.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("enunciado", "versao_enunciado", "evento", "salto_numeracao")
    }


def _coletar(ambiente: Ambiente) -> dict[str, object]:
    conexao, pasta, _, cliente = ambiente
    return rg.coletar(conexao, pasta, cliente, HOJE)


def test_primeira_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    resultado = _coletar(ambiente)
    assert _contar(conexao) == {
        "enunciado": 3,
        "versao_enunciado": 3,
        "evento": 3,
        "salto_numeracao": 1,
    }
    assert resultado["maior_numero"] == 4
    assert resultado["ultima_atualizacao"] == "30/11/2026 16:05:17"
    assert [(m, c) for m, _, c in site.pedidos if m == "POST"] == [
        ("POST", "tipo=com"),
        ("POST", "tipo=sem"),
    ]
    segunda = _coletar(ambiente)
    assert _contar(conexao) == {
        "enunciado": 3,
        "versao_enunciado": 3,
        "evento": 3,
        "salto_numeracao": 1,
    }
    contagens = segunda["contagens"]
    assert isinstance(contagens, dict)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "eventos_erro_novos"):
        assert contagens.get(chave, 0) == 0


def test_tese_exatamente_como_no_json(ambiente: Ambiente) -> None:
    conexao, pasta, _, _ = ambiente
    _coletar(ambiente)
    caminho, texto_tipo, campos = conexao.execute(
        "SELECT caminho_txt, texto_tipo, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'STF:TEMA_RG:1'"
    ).fetchone()
    assert texto_tipo == "TESE"
    assert (
        pasta / caminho
    ).read_bytes() == "Tese inventada do tema um, com espaço no fim. ".encode()
    campos = json.loads(campos)
    assert campos == {
        "numeroTema": "1",
        "incidente": "1000001",
        "siglaClasse": "RE",
        "numeroProcesso": "100001",
        "dataAndamento": "21/03/2013",
        "lista": "com",
        "Última Atualização": "30/11/2026 16:05:17",
        "metodo_texto": "json_campo",
    }


def test_situacao_pela_lista(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    resultado = _coletar(ambiente)
    assert resultado["situacao"] == {
        "Com repercussão geral (lista de teses)": 2,
        "Sem repercussão geral (lista de teses)": 1,
    }
    dois = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = 'STF:TEMA_RG:2'"
        ).fetchone()[0]
    )
    assert dois["situacao"] == "Sem repercussão geral (lista de teses)"
    assert dois["situacao_convertida"] == "vigente"


def test_salto_explicado_uma_vez(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    _coletar(ambiente)
    _coletar(ambiente)
    saltos = conexao.execute("SELECT especie, numero, explicacao FROM salto_numeracao").fetchall()
    assert [tuple(s) for s in saltos] == [
        (
            "TEMA_RG",
            "3",
            "não aparece em teses de repercussão geral (com e sem) em 2026-11-30",
        )
    ]


def test_tema_nas_duas_listas_vira_duplicidade(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    repetido = dict(site.listas["com"][0], descricaoTese="Outra tese.")
    site.listas["sem"].append(repetido)
    _coletar(ambiente)
    _coletar(ambiente)
    dados = [
        json.loads(r[0])
        for r in conexao.execute("SELECT dados_json FROM evento WHERE tipo_evento = 'DUPLICIDADE'")
    ]
    assert len(dados) == 1
    assert dados[0]["lista_mantida"] == "com"
    assert dados[0]["item"]["descricaoTese"] == "Outra tese."


def test_tese_vazia_vira_quebra(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    site.listas["sem"][0]["descricaoTese"] = " "
    resultado = _coletar(ambiente)
    contagens = resultado["contagens"]
    assert isinstance(contagens, dict)
    assert contagens["itens_com_erro"] == 1
    assert _contar(conexao)["enunciado"] == 2
    assert _contar(conexao)["salto_numeracao"] == 1


def test_json_sem_campo_obrigatorio_para(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    del site.listas["com"][0]["descricaoTese"]
    with pytest.raises(rg.FonteInvalida):
        _coletar(ambiente)
    assert _contar(conexao)["enunciado"] == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = rg.inspecionar(cliente)
    assert relatorio["maior_numero"] == 4
    assert relatorio["ausentes"] == [3]
    assert relatorio["listas"]["com"]["itens"] == 2
    assert _contar(conexao)["evento"] == 0
