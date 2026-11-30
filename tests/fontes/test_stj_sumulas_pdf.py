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
from claw_precedentes.fontes import stj_sumulas_pdf as fonte_pdf
from claw_precedentes.vocabulario import converter_situacao
from tests.fixtures.stj_sumulas_pdf.gerador import carregar_paginas, gerar_pdf

HOJE = date(2026, 11, 30)
ESPERADOS = {
    "STJ:SUMULA:5": "Primeira linha inventada do enunciado cinco, com  espaço duplo & símbolo,"
    "\nsegunda linha do enunciado cinco.",
    "STJ:SUMULA:4": "Enunciado quatro, redação atual.",
    "STJ:SUMULA:2": "Enunciado dois começa na página dois\ne termina na página três.",
    "STJ:SUMULA:1": "Enunciado um (com parêntese interno) inventado.",
}


class Site:
    def __init__(self) -> None:
        self.paginas = carregar_paginas()
        self.desafio = False
        self.pedidos: list[str] = []

    def trocar(self, antes: str, depois: str) -> None:
        for linhas in self.paginas:
            for i, linha in enumerate(linhas):
                if antes in linha:
                    linhas[i] = linha.replace(antes, depois, 1)
                    return
        raise AssertionError(antes)

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if url == fonte_pdf.URL_PDF:
            if self.desafio:
                return httpx.Response(403, headers={"cf-mitigated": "challenge"})
            return httpx.Response(
                200,
                content=gerar_pdf(self.paginas),
                headers={"Content-Type": "application/pdf"},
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


def _coletar(ambiente: Ambiente) -> dict[str, object]:
    conexao, pasta, _, cliente = ambiente
    return fonte_pdf.coletar(conexao, pasta, cliente, HOJE)


def _contar(conexao: sqlite3.Connection) -> dict[str, int]:
    return {
        t: conexao.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("enunciado", "versao_enunciado", "evento", "salto_numeracao")
    }


def _tipos(conexao: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conexao.execute("SELECT tipo_evento FROM evento ORDER BY id")]


def _campos(conexao: sqlite3.Connection, external_id: str) -> dict[str, object]:
    linha = conexao.execute(
        "SELECT campos_fonte_json FROM versao_enunciado WHERE external_id = ?"
        " ORDER BY id DESC LIMIT 1",
        (external_id,),
    ).fetchone()
    resultado: dict[str, object] = json.loads(linha[0])
    return resultado


def test_primeira_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    resultado = _coletar(ambiente)
    assert _contar(conexao) == {
        "enunciado": 4,
        "versao_enunciado": 4,
        "evento": 4,
        "salto_numeracao": 1,
    }
    assert _tipos(conexao) == ["COLETA"] * 4
    assert resultado["maior_numero"] == 5
    assert resultado["contagens"] == {
        "itens_lidos": 4,
        "sumulas_lidas": 4,
        "enunciados_novos": 4,
        "versoes_novas": 4,
        "mudancas_situacao": 0,
        "saltos_novos": 1,
    }
    segunda = _coletar(ambiente)
    assert _contar(conexao) == {
        "enunciado": 4,
        "versao_enunciado": 4,
        "evento": 4,
        "salto_numeracao": 1,
    }
    contagens = segunda["contagens"]
    assert isinstance(contagens, dict)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "eventos_erro_novos"):
        assert contagens.get(chave, 0) == 0


def test_txt_igual_ao_texto_inventado(ambiente: Ambiente) -> None:
    conexao, pasta, _, _ = ambiente
    _coletar(ambiente)
    for external_id, esperado in ESPERADOS.items():
        caminho, texto_tipo = conexao.execute(
            "SELECT caminho_txt, texto_tipo FROM versao_enunciado WHERE external_id = ?",
            (external_id,),
        ).fetchone()
        assert texto_tipo == "ENUNCIADO"
        assert (pasta / caminho).read_bytes() == esperado.encode("utf-8")


def test_campos_literais(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    _coletar(ambiente)
    cinco = _campos(conexao, "STJ:SUMULA:5")
    assert cinco["rotulo"] == "●SÚMULA 5 VEJA MAIS"
    assert cinco["marca"] is None
    assert cinco["orgao"] == "TERCEIRA SEÇÃO"
    assert cinco["julgado em"] == "1/2/2024"
    assert cinco["publicacao"] == "DJe de 3/2/2024"
    assert cinco["parenteses"] == "(TERCEIRA SEÇÃO, julgado em\n1/2/2024, DJe de 3/2/2024)"
    assert cinco["pagina"] == 1
    assert cinco["metodo_texto"] == "pdf_pypdf_v1"
    assert cinco["versao_pypdf"] == "7.2.0"
    quatro = _campos(conexao, "STJ:SUMULA:4")
    assert str(quatro["texto_apos_parenteses"]).endswith("\nEnunciados das\nSúmulas do STJ")
    assert str(quatro["texto_apos_parenteses"]).startswith("  SÚMULA\nALTERADA:")
    dois = _campos(conexao, "STJ:SUMULA:2")
    assert dois["julgado em"] is None
    assert dois["publicacao"] == "DJ 15/03/1999, p. 326, DJ\n25/02/1999, p. 77"
    assert dois["orgao"] == "CORTE ESPECIAL"
    assert dois["pagina"] == 2
    assert _campos(conexao, "STJ:SUMULA:1")["orgao"] == "PRIMEIRA\nSEÇÃO"


def test_situacao_pelo_rotulo(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    resultado = _coletar(ambiente)
    assert resultado["situacao"] == {
        "Em vigor (PDF de enunciados)": 1,
        "SÚMULA ALTERADA": 1,
        "SÚMULA CANCELADA": 1,
        "SÚMULA REVOGADA": 1,
    }
    situacoes = {
        r[0]: json.loads(r[1])["situacao"]
        for r in conexao.execute(
            "SELECT external_id, dados_json FROM evento WHERE tipo_evento = 'COLETA'"
        )
    }
    assert situacoes["STJ:SUMULA:2"] == "SÚMULA CANCELADA"
    convertidas = {k: converter_situacao("STJ", v) for k, v in situacoes.items()}
    assert convertidas == {
        "STJ:SUMULA:5": "vigente",
        "STJ:SUMULA:4": "alterado",
        "STJ:SUMULA:2": "cancelado",
        "STJ:SUMULA:1": "cancelado",
    }


def test_salto_gravado_uma_vez(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    _coletar(ambiente)
    _coletar(ambiente)
    saltos = conexao.execute(
        "SELECT court_name, especie, orgao, numero, explicacao FROM salto_numeracao"
    ).fetchall()
    assert [tuple(s) for s in saltos] == [
        ("STJ", "SUMULA", None, "3", "não aparece no PDF de enunciados em 2026-11-30")
    ]


def test_texto_mudado_gera_versao(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    _coletar(ambiente)
    site.trocar("Enunciado quatro, redação atual.", "Enunciado quatro, redação nova.")
    resultado = _coletar(ambiente)
    assert resultado["contagens"]["versoes_novas"] == 1  # type: ignore[index]
    assert _tipos(conexao)[4:] == ["NOVA_VERSAO_TEXTO"]


def test_marca_retirada_gera_mudanca_de_situacao(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    _coletar(ambiente)
    site.trocar("●SÚMULA 2 (SÚMULA CANCELADA) VEJA MAIS", "●SÚMULA 2 VEJA MAIS")
    _coletar(ambiente)
    assert _tipos(conexao)[4:] == ["MUDANCA_SITUACAO"]
    dados = json.loads(
        conexao.execute("SELECT dados_json FROM evento ORDER BY id DESC LIMIT 1").fetchone()[0]
    )
    assert dados == {
        "situacao_anterior": "SÚMULA CANCELADA",
        "situacao_nova": "Em vigor (PDF de enunciados)",
        "situacao_convertida": "vigente",
    }


def test_item_sem_parenteses_vira_quebra_uma_vez(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    site.trocar("(PRIMEIRA", "PRIMEIRA")
    primeira = _coletar(ambiente)
    segunda = _coletar(ambiente)
    assert _tipos(conexao).count("QUEBRA_COLETA") == 1
    assert primeira["contagens"]["eventos_erro_novos"] == 1  # type: ignore[index]
    assert segunda["contagens"].get("eventos_erro_novos", 0) == 0  # type: ignore[attr-defined]
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'QUEBRA_COLETA'"
        ).fetchone()[0]
    )
    assert dados["linha"] == 1
    assert dados["sha256_linha"].startswith("sha256:")
    assert dados["item"].startswith("●SÚMULA 1 (SÚMULA REVOGADA) VEJA MAIS\n")
    assert _contar(conexao)["salto_numeracao"] == 1


def test_sumula_repetida_vira_duplicidade(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    site.paginas[2][-1:-1] = [
        "●SÚMULA 5 VEJA MAIS",
        "Outra redação. (TERCEIRA SEÇÃO, julgado em 1/2/2024, DJe de 3/2/2024)",
    ]
    _coletar(ambiente)
    _coletar(ambiente)
    assert _tipos(conexao).count("DUPLICIDADE") == 1
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'DUPLICIDADE'"
        ).fetchone()[0]
    )
    assert dados["linha"] == 5
    assert dados["pagina_mantida"] == 1
    assert dados["pagina"] == 3


def _ultimo_erro(conexao: sqlite3.Connection) -> tuple[str, str]:
    fase, erro = conexao.execute(
        "SELECT fase, erro FROM execucao_evento ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return fase, erro


def test_rodape_ausente_para_sem_gravar(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    site.paginas[1].pop()
    with pytest.raises(fonte_pdf.FonteInvalida, match="página 2"):
        _coletar(ambiente)
    assert _contar(conexao)["enunciado"] == 0
    assert _ultimo_erro(conexao)[0] == "ERRO"


def test_rotulo_fora_do_padrao_para(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    site.trocar("●SÚMULA 4 (SÚMULA ALTERADA) VEJA MAIS", "●SÚMULA 4 (alterada) VEJA MAIS")
    with pytest.raises(fonte_pdf.FonteInvalida, match="●"):
        _coletar(ambiente)
    assert _contar(conexao)["evento"] == 0


def test_desafio_anti_robo_pula_a_fonte(ambiente: Ambiente) -> None:
    conexao, _, site, _ = ambiente
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        _coletar(ambiente)
    fase, erro = _ultimo_erro(conexao)
    assert fase == "ERRO"
    assert erro.startswith("fonte pulada: AcessoBloqueado: ")
    assert sum(u == fonte_pdf.URL_PDF for u in site.pedidos) == 1


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = fonte_pdf.inspecionar(cliente)
    assert relatorio["paginas"] == 3
    assert relatorio["maior_numero"] == 5
    assert relatorio["ausentes"] == [3]
    assert relatorio["marcas"]["SÚMULA CANCELADA"] == 1
    assert [e["numero"] for e in relatorio["exemplos"]] == ["5", "4", "2"]
    assert relatorio["texto_antes_do_primeiro_rotulo"] == ""
    assert _contar(conexao) == {
        "enunciado": 0,
        "versao_enunciado": 0,
        "evento": 0,
        "salto_numeracao": 0,
    }


def test_remover_rodapes() -> None:
    assert fonte_pdf.remover_rodapes(["a\nscon.stj.jus.br/SCON/sumstj/ 1"]) == ["a"]
    with pytest.raises(fonte_pdf.FonteInvalida):
        fonte_pdf.remover_rodapes(["a\nscon.stj.jus.br/SCON/sumstj/ 7"])
