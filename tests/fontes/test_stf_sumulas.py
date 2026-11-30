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
from claw_precedentes.fontes import stf_paginas_sumulas as paginas
from claw_precedentes.fontes import stf_sumulas, stf_sumulas_vinculantes
from claw_precedentes.vocabulario import converter_situacao

FIXTURES = Path(__file__).parents[1] / "fixtures" / "stf"
HOJE = date(2026, 11, 30)
URL = "https://portal.stf.jus.br/jurisprudencia/sumariosumulas.asp?base="


class Site:
    def __init__(self) -> None:
        self.arquivos: dict[str, str] = {
            f"{URL}26": "lista_sv.html",
            f"{URL}30": "lista_sumulas.html",
        }
        for base, prefixo, ids in ((26, "sv", (101, 102, 104)), (30, "s", (201, 202, 203, 204))):
            for i in ids:
                self.arquivos[f"{URL}{base}&sumula={i}"] = f"{prefixo}_{i}.html"
        self.conteudo = {
            url: (FIXTURES / nome).read_text(encoding="utf-8")
            for url, nome in self.arquivos.items()
        }
        self.desafio = False
        self.pedidos: list[str] = []

    def trocar(self, url: str, antes: str, depois: str) -> None:
        assert antes in self.conteudo[url]
        self.conteudo[url] = self.conteudo[url].replace(antes, depois, 1)

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url in self.conteudo:
            return httpx.Response(
                200, text=self.conteudo[url], headers={"Content-Type": "text/html"}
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


def _txt(conexao: sqlite3.Connection, pasta: Path, external_id: str) -> str:
    caminho: str = conexao.execute(
        "SELECT caminho_txt FROM versao_enunciado WHERE external_id = ? ORDER BY id DESC",
        (external_id,),
    ).fetchone()[0]
    return (pasta / caminho).read_bytes().decode("utf-8")


def _campos(conexao: sqlite3.Connection, external_id: str) -> dict[str, object]:
    dados: dict[str, object] = json.loads(
        conexao.execute(
            "SELECT campos_fonte_json FROM versao_enunciado WHERE external_id = ? ORDER BY id DESC",
            (external_id,),
        ).fetchone()[0]
    )
    return dados


def _situacoes(conexao: sqlite3.Connection) -> dict[str, object]:
    return {
        r[0]: json.loads(r[1])
        for r in conexao.execute(
            "SELECT external_id, dados_json FROM evento WHERE tipo_evento = 'COLETA'"
        )
    }


def test_vinculantes_primeira_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = stf_sumulas_vinculantes.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao) == {
        "enunciado": 3,
        "versao_enunciado": 3,
        "evento": 3,
        "salto_numeracao": 1,
    }
    assert resultado["maior_numero"] == 4
    assert resultado["contagens"]["sumulas_lidas"] == 3
    segunda = stf_sumulas_vinculantes.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["evento"] == 3
    assert _contar(conexao)["salto_numeracao"] == 1
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0
    salto = conexao.execute("SELECT especie, numero, explicacao FROM salto_numeracao").fetchone()
    assert tuple(salto) == (
        "SUMULA_VINCULANTE",
        "3",
        "não aparece em lista oficial de súmulas vinculantes do STF em 2026-11-30",
    )


def test_vinculantes_texto_e_campos(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    stf_sumulas_vinculantes.coletar(conexao, pasta, cliente, HOJE)
    assert _txt(conexao, pasta, "STF:SUMULA_VINCULANTE:1") == (
        "Enunciado vinculante inventado um, com A & B\ne segunda linha\xa0final."
    )
    campos = _campos(conexao, "STF:SUMULA_VINCULANTE:1")
    assert campos["titulo"] == "Súmula Vinculante\xa01"
    assert campos["metodo_texto"] == "html_v1+pontas"
    assert campos["marca_no_texto"] is None
    assert campos["url"] == f"{URL}26&sumula=101"
    secoes = campos["secoes"]
    assert isinstance(secoes, dict)
    assert secoes["Precedente Representativo"] == "Texto inventado do precedente."
    assert secoes["Observação"].startswith("●\xa0Tema 9 de Repercussão Geral")
    dois = _txt(conexao, pasta, "STF:SUMULA_VINCULANTE:2")
    assert dois == "Enunciado vinculante inventado dois, cancelado, sem marca no fim."


def test_vinculantes_situacao_literal_com_caractere_invisivel(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    stf_sumulas_vinculantes.coletar(conexao, pasta, cliente, HOJE)
    coletas = _situacoes(conexao)
    dois = coletas["STF:SUMULA_VINCULANTE:2"]
    assert isinstance(dois, dict)
    assert dois["situacao"] == "(cance​lada)"
    assert dois["situacao_convertida"] == "cancelado"
    um = coletas["STF:SUMULA_VINCULANTE:1"]
    assert isinstance(um, dict)
    assert um["situacao"] == "Em vigor (lista oficial do STF)"
    assert um["situacao_convertida"] == "vigente"


def test_sumulas_marca_no_fim_sai_do_texto(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _txt(conexao, pasta, "STF:SUMULA:2") == "Enunciado inventado dois, cancelado."
    assert _campos(conexao, "STF:SUMULA:2")["marca_no_texto"] == "(cancelada)"
    assert _txt(conexao, pasta, "STF:SUMULA:3") == (
        "Enunciado inventado três (revogada) e o texto continua."
    )
    assert _campos(conexao, "STF:SUMULA:3")["marca_no_texto"] is None
    assert resultado["marcas_no_texto"] == [2, 4]
    assert converter_situacao("STF", "(revogada)") == "cancelado"


def test_sumula_so_com_marca_fica_sem_texto(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["sem_texto"] == 1
    assert _contar(conexao) == {
        "enunciado": 4,
        "versao_enunciado": 3,
        "evento": 4,
        "salto_numeracao": 0,
    }
    quatro = _situacoes(conexao)["STF:SUMULA:4"]
    assert quatro == {
        "situacao": "(cancelada)",
        "situacao_convertida": "cancelado",
        "sem_texto": True,
    }
    stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["evento"] == 4


def test_sumulas_mudanca_de_texto_e_de_situacao(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    site.trocar(f"{URL}30&sumula=201", "Enunciado inventado um.", "Enunciado inventado um, novo.")
    site.trocar(f"{URL}30", "Súmula 3 <em>(revogada)</em>", "Súmula 3 <em>(superada)</em>")
    resultado = stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["versoes_novas"] == 1
    assert resultado["contagens"]["mudancas_situacao"] == 1
    tipos = [r[0] for r in conexao.execute("SELECT tipo_evento FROM evento ORDER BY id")]
    assert sorted(tipos[4:]) == ["MUDANCA_SITUACAO", "NOVA_VERSAO_TEXTO"]


def test_pagina_que_nao_confere_para_antes_de_gravar(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(f"{URL}30&sumula=202", "Súmula 2 <em>", "Súmula 22 <em>")
    with pytest.raises(paginas.FonteInvalida, match="3 páginas lidas de 4"):
        stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["enunciado"] == 0
    assert _contar(conexao)["evento"] == 0
    fase = conexao.execute("SELECT fase FROM execucao_evento ORDER BY id DESC LIMIT 1").fetchone()[
        0
    ]
    assert fase == "ERRO"


def test_item_repetido_na_lista_vira_duplicidade(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(
        f"{URL}30",
        "</div></div>",
        '</div><div class="sumula-item"><a href="sumariosumulas.asp?base=30&amp;sumula=201">'
        "Súmula 1</a></div></div>",
    )
    stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    stf_sumulas.coletar(conexao, pasta, cliente, HOJE)
    tipos = [r[0] for r in conexao.execute("SELECT tipo_evento FROM evento")]
    assert tipos.count("DUPLICIDADE") == 1


def test_lista_fora_do_padrao_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(f"{URL}30", "Súmula 1\n", "Enunciado 1\n")
    with pytest.raises(paginas.FonteInvalida, match="fora do padrão"):
        stf_sumulas.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_pula_a_fonte(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        stf_sumulas_vinculantes.coletar(conexao, pasta, cliente, HOJE)
    erro = conexao.execute("SELECT erro FROM execucao_evento ORDER BY id DESC LIMIT 1").fetchone()[
        0
    ]
    assert erro.startswith("fonte pulada: AcessoBloqueado: ")


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = stf_sumulas.inspecionar(cliente)
    assert relatorio["itens"] == 4
    assert relatorio["ausentes"] == []
    assert relatorio["exemplos"][1]["marca_no_texto"] == "(cancelada)"
    assert _contar(conexao)["evento"] == 0
