import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import (
    tst_livro,
    tst_orientacoes_jurisprudenciais,
    tst_precedentes_normativos,
    tst_sumulas,
)
from claw_precedentes.vocabulario import converter_situacao

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tst"
HOJE = date(2026, 11, 30)
URL_RTF = "https://www.tst.jus.br/documents/d/guest/livro-exemplo-rtf"


class Site:
    def __init__(self) -> None:
        self.conteudo: dict[str, bytes] = {
            tst_livro.URL_PAGINA: (FIXTURES / "livro.html").read_bytes(),
            URL_RTF: (FIXTURES / "livro.rtf").read_bytes(),
        }
        self.extra: dict[str, httpx.Response] = {}
        self.pedidos: list[str] = []

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if url in self.extra:
            return self.extra[url]
        if url in self.conteudo:
            return httpx.Response(200, content=self.conteudo[url])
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


def _coleta(conexao: sqlite3.Connection, external_id: str) -> dict[str, object]:
    dados: dict[str, object] = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados


def test_sumulas_contagens_saltos_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao) == {
        "enunciado": 4,
        "versao_enunciado": 3,
        "evento": 4,
        "salto_numeracao": 1,
    }
    assert resultado["revisao_rtf"] == "2025-09-26 11:19"
    assert resultado["por_orgao"]["SUM"]["ausentes"] == [3]
    assert resultado["contagens"]["sem_texto"] == 1
    salto = conexao.execute("SELECT especie, orgao, numero, explicacao FROM salto_numeracao")
    assert tuple(salto.fetchone()) == (
        "SUMULA",
        None,
        "3",
        "não aparece no Livro de Súmulas, OJs e PNs do TST em 2026-11-30",
    )
    segunda = tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["evento"] == 4
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_sumula_texto_igual_ao_rtf_e_campos(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _txt(conexao, pasta, "TST:SUMULA:1") == (
        "Texto inventado da súmula um, com prazo e “aspas”."
    )
    assert _txt(conexao, pasta, "TST:SUMULA:2") == (
        "I - Primeiro item inventado. (ex-OJ nº 9 da SBDI-1 - inserida em 01.01.2000)\n"
        "II - Segundo item inventado,\ncom quebra suave e\xa0espaço inseparável."
    )
    campos = _campos(conexao, "TST:SUMULA:1")
    assert campos["cabecalho"] == "SUM-1\tPRAZO INVENTADO (mantida) - Res. 1/2003, DJ 19.11.2003"
    assert campos["historico"] == (
        "Histórico:\nRedação original - RA 1/1969\nNº 1 Texto antigo inventado da súmula um."
    )
    assert campos["metodo_texto"] == "rtf_v1+pontas"
    assert campos["url_rtf"] == URL_RTF
    assert _campos(conexao, "TST:SUMULA:2")["ex_referencias"] == [
        "(ex-OJ nº 9 da SBDI-1 - inserida em 01.01.2000)"
    ]


def test_sumula_situacao_literal_e_marca_no_fim(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _coleta(conexao, "TST:SUMULA:1")["situacao"] == "(mantida)"
    assert _coleta(conexao, "TST:SUMULA:1")["situacao_convertida"] == "vigente"
    assert _coleta(conexao, "TST:SUMULA:2")["situacao_convertida"] == "alterado"
    assert _coleta(conexao, "TST:SUMULA:4") == {
        "situacao": "(cancelada)",
        "situacao_convertida": "cancelado",
        "sem_texto": True,
    }
    assert _txt(conexao, pasta, "TST:SUMULA:5") == "Texto inventado da súmula cinco."
    assert _campos(conexao, "TST:SUMULA:5")["marca_no_texto"] == "(cancelada)"
    assert resultado["marcas_no_texto"] == ["SUM-5"]


def test_ojs_por_orgao_mesmo_numero_dois_identificadores(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tst_orientacoes_jurisprudenciais.coletar(conexao, pasta, cliente, HOJE)
    ids = {r[0] for r in conexao.execute("SELECT external_id FROM enunciado")}
    assert ids == {
        "TST:OJ:PLENO:1",
        "TST:OJ:SDI1:1",
        "TST:OJ:SDI1:2",
        "TST:OJ:SDI2:1",
    }
    assert _txt(conexao, pasta, "TST:OJ:SDI1:1") == "Texto inventado da OJ um da SBDI-1."
    assert _txt(conexao, pasta, "TST:OJ:SDI2:1") == (
        "Texto inventado da OJ um da SBDI-2 com hífen‑inseparavel."
    )
    assert _coleta(conexao, "TST:OJ:SDI1:2")["situacao_convertida"] == "superado"
    assert _coleta(conexao, "TST:OJ:SDI2:1")["situacao_convertida"] == "alterado"
    assert _coleta(conexao, "TST:OJ:PLENO:1")["situacao"] == (
        "Sem marca de situação no Livro do TST"
    )
    saltos = conexao.execute("SELECT especie, orgao, numero FROM salto_numeracao").fetchall()
    assert [tuple(s) for s in saltos] == [("OJ", "SDI1", "3")]
    assert resultado["por_orgao"]["OJ-SDI1"]["lidos"] == 3
    assert resultado["por_orgao"]["OJ-SDC"]["lidos"] == 0


def test_ojs_erros_sem_repetir(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tst_orientacoes_jurisprudenciais.coletar(conexao, pasta, cliente, HOJE)
    motivos = sorted(e["motivo"] for e in resultado["erros"])
    assert motivos == [
        "rótulo de órgão fora da tabela",
        "rótulo repetido no Livro: OJ-SDI1-1",
        "situação fora da tabela de prefixos",
    ]
    tipos = sorted(r[0] for r in conexao.execute("SELECT tipo_evento FROM evento"))
    assert tipos.count("QUEBRA_COLETA") == 2
    assert tipos.count("DUPLICIDADE") == 1
    assert _txt(conexao, pasta, "TST:OJ:SDI1:1") == "Texto inventado da OJ um da SBDI-1."
    tst_orientacoes_jurisprudenciais.coletar(conexao, pasta, cliente, HOJE)
    assert len(list(conexao.execute("SELECT 1 FROM evento"))) == len(tipos)


def test_precedentes_normativos(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = tst_precedentes_normativos.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["por_orgao"]["PN"]["ausentes"] == [2]
    assert _campos(conexao, "TST:PRECEDENTE_NORMATIVO:1")["positivo_negativo"] == "positivo"
    tres = _coleta(conexao, "TST:PRECEDENTE_NORMATIVO:3")
    assert tres["situacao"] == "(cancelado pela SDC em sessão de 14.09.1998)"
    assert tres["situacao_convertida"] == "cancelado"
    assert _txt(conexao, pasta, "TST:PRECEDENTE_NORMATIVO:3") == (
        "Texto inventado do precedente normativo três."
    )


def test_mudanca_de_texto_e_de_situacao(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    rtf = site.conteudo[URL_RTF]
    rtf = rtf.replace(b"com prazo e", b"com prazo novo e")
    rtf = rtf.replace(b"ITENS INVENTADOS (nova reda", b"ITENS INVENTADOS (cancelada) (nova reda")
    rtf = rtf.replace(b"(cancelada) (nova reda\\'e7\\'e3o)", b"(nova reda\\'e7\\'e3o) (cancelada)")
    site.conteudo[URL_RTF] = rtf
    resultado = tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["versoes_novas"] == 1
    assert resultado["contagens"]["mudancas_situacao"] == 1
    assert converter_situacao("TST", "(cancelada)") == "cancelado"


def test_sem_link_rtf_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.conteudo[tst_livro.URL_PAGINA] = b"<html><a href='/x'>Vers\xc3\xa3o PDF</a></html>"
    with pytest.raises(tst_livro.FonteInvalida, match="Versão RTF"):
        tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["enunciado"] == 0


def test_rtf_redirecionado_para_dominio_proibido_pula_a_fonte(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.extra[URL_RTF] = httpx.Response(
        302, headers={"Location": "https://jurisprudencia.tst.jus.br/livro.rtf"}
    )
    site.extra["https://jurisprudencia.tst.jus.br/robots.txt"] = httpx.Response(
        200, text="User-agent: *\nDisallow: /"
    )
    with pytest.raises(AcessoProibido):
        tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert "https://jurisprudencia.tst.jus.br/livro.rtf" not in site.pedidos
    erro = conexao.execute("SELECT erro FROM execucao_evento ORDER BY id DESC LIMIT 1").fetchone()
    assert erro[0].startswith("fonte pulada: AcessoProibido: ")


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = tst_orientacoes_jurisprudenciais.inspecionar(cliente)
    assert relatorio["por_orgao"]["OJ-SDI1"]["itens"] == 4
    assert relatorio["rotulos_desconhecidos"] == [(38, "OJ-XYZ-1\tÓRGÃO INVENTADO")]
    assert relatorio["situacoes_fora_da_tabela"] == [("OJ-SDI1-4", ["(revogada pela Res. 9/2020)"])]
    assert _contar(conexao)["evento"] == 0


def test_reconversao_grava_so_mudanca_de_situacao(
    ambiente: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    from claw_precedentes import execucao, registro, vocabulario

    conexao, pasta, _, cliente = ambiente
    tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    antes = _contar(conexao)
    original = vocabulario.ler_json

    def tabela_nova(nome: str) -> dict[str, object]:
        dados = original(nome)
        if nome == "conversao_situacao":
            dados["prefixos"]["TST"]["mantid"] = "alterado"
            dados["versao"] = "9.9"
        return dados

    monkeypatch.setattr(vocabulario, "ler_json", tabela_nova)
    monkeypatch.setattr(registro, "ler_json", tabela_nova)
    exec_id = execucao.iniciar(conexao, "reconversao", "TST")
    assert registro.reconverter_situacoes(conexao, "TST", exec_id) == ["TST:SUMULA:1"]
    assert registro.reconverter_situacoes(conexao, "TST", exec_id) == []
    depois = _contar(conexao)
    assert depois == {**antes, "evento": antes["evento"] + 1}
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'MUDANCA_SITUACAO'"
        ).fetchone()[0]
    )
    assert dados == {
        "situacao_anterior": "(mantida)",
        "situacao_nova": "(mantida)",
        "situacao_convertida_anterior": "vigente",
        "situacao_convertida": "alterado",
        "motivo": "reconversão pela tabela conversao_situacao 9.9",
    }
    monkeypatch.undo()
    resultado = tst_sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"].get("mudancas_situacao", 0) == 0
