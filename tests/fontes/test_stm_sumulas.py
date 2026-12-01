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
from claw_precedentes.fontes import stm_sumulas as stm
from claw_precedentes.vocabulario import converter_especie

FIXTURE = Path(__file__).parents[1] / "fixtures" / "stm" / "sumulas.html"
HOJE = date(2026, 11, 30)


class Site:
    def __init__(self) -> None:
        self.pagina = FIXTURE.read_text(encoding="utf-8")
        self.desafio = False
        self.pedidos: list[str] = []

    def trocar(self, antes: str, depois: str) -> None:
        assert antes in self.pagina
        self.pagina = self.pagina.replace(antes, depois, 1)

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url == stm.URL_PAGINA:
            return httpx.Response(200, text=self.pagina)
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


def _versao(
    conexao: sqlite3.Connection, pasta: Path, external_id: str
) -> tuple[str, dict[str, object]]:
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = ? ORDER BY id DESC",
        (external_id,),
    ).fetchone()
    return (pasta / caminho).read_bytes().decode("utf-8"), json.loads(campos)


def _coleta(conexao: sqlite3.Connection, external_id: str) -> dict[str, object]:
    dados: dict[str, object] = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados


def test_ler_pagina_recorta_cabecalho_verbete_e_referencias() -> None:
    leitura = stm.ler_pagina(FIXTURE.read_text(encoding="utf-8"))
    assert [s.numero for s in leitura.sumulas] == [1, 2, 4, 5]
    assert leitura.rejeitados == []
    assert leitura.selos == ["Expirado"]
    um, dois, quatro, cinco = leitura.sumulas
    assert um.marca == "Cancelada"
    assert um.situacao == "Cancelada"
    assert um.publicacao == "(DJ 1 Nº 10, de 01/02/90)"
    assert um.texto_anterior is True
    assert um.texto == (
        'Enunciado inventado número um, sobre\xa0regra fictícia, alínea "a”, do código de exemplo.'
    )
    assert um.publicacao_verbete == "(DJ1,\xa002-03-1980, p. 100)."
    assert um.referencias == (
        stm.Referencia(
            "Apelação nº 100/XX",
            "https://www.stm.jus.br/images/acordaos/sumula-01/01Ap%20100-XX.pdf",
            "Sessão de 01/01/70",
        ),
        stm.Referencia("Art. 1º da Lei Inventada", None, None),
    )
    assert dois.marca == ""
    assert dois.situacao == stm.SITUACAO_SEM_MARCA
    assert dois.publicacao == "(Republicada no DJ 1 Nº 10, de 01/02/90)"
    assert dois.texto == '"Enunciado inventado número dois, entre aspas."'
    assert dois.publicacao_verbete == "(Aprovada – DJ1, 02.03.1980, p. 100)."
    assert dois.texto_anterior is False
    assert quatro.texto == '"Enunciado inventado número quatro, com ponto fora das aspas".'
    assert quatro.publicacao_verbete is None
    assert quatro.referencias == ()
    assert cinco.publicacao == "( DJe N° 30, de 04.05.19)"
    assert cinco.texto == (
        '"Enunciado inventado número cinco (com parêntese interno) e sem publicação no fim."'
    )
    assert cinco.publicacao_verbete is None


def test_contagens_saltos_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    resultado = stm.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao) == {
        "enunciado": 4,
        "versao_enunciado": 4,
        "evento": 4,
        "salto_numeracao": 1,
    }
    assert resultado["saltos_novos"] == [3]
    assert resultado["maior_numero"] == 5
    assert resultado["situacao"] == {"Cancelada": 1, stm.SITUACAO_SEM_MARCA: 3}
    assert resultado["selos_do_artigo"] == ["Expirado"]
    assert [u for u in site.pedidos if not u.endswith("robots.txt")] == [stm.URL_PAGINA]
    segunda = stm.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["evento"] == 4
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_texto_e_campos_gravados(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    stm.coletar(conexao, pasta, cliente, HOJE)
    texto, campos = _versao(conexao, pasta, "STM:SUMULA:2")
    assert texto == '"Enunciado inventado número dois, entre aspas."'
    assert campos["publicacao"] == "(Republicada no DJ 1 Nº 10, de 01/02/90)"
    assert campos["publicacao_verbete"] == "(Aprovada – DJ1, 02.03.1980, p. 100)."
    assert campos["selos_do_artigo"] == ["Expirado"]
    assert campos["metodo_texto"] == "html_v1+pontas"
    _, campos_um = _versao(conexao, pasta, "STM:SUMULA:1")
    assert campos_um["texto_anterior"] is True
    assert campos_um["referencias"] == [
        {
            "texto": "Apelação nº 100/XX",
            "url": "https://www.stm.jus.br/images/acordaos/sumula-01/01Ap%20100-XX.pdf",
            "sessao": "Sessão de 01/01/70",
        },
        {"texto": "Art. 1º da Lei Inventada", "url": None, "sessao": None},
    ]
    assert _coleta(conexao, "STM:SUMULA:1")["situacao_convertida"] == "cancelado"
    assert _coleta(conexao, "STM:SUMULA:4")["situacao_convertida"] == "vigente"


def test_situacao_fora_da_tabela_vira_quebra_sem_repetir(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar("SÚMULA Nº 4 - (DJe", "SÚMULA Nº 4 - Revogada (DJe")
    resultado = stm.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert resultado["saltos_novos"] == [3]
    quebras = conexao.execute(
        "SELECT dados_json FROM evento WHERE tipo_evento = 'QUEBRA_COLETA'"
    ).fetchall()
    assert len(quebras) == 1
    assert "situação fora da tabela" in json.loads(quebras[0][0])["motivo"]
    assert (
        conexao.execute(
            "SELECT COUNT(*) FROM enunciado WHERE external_id = 'STM:SUMULA:4'"
        ).fetchone()[0]
        == 0
    )
    stm.coletar(conexao, pasta, cliente, HOJE)
    assert (
        conexao.execute(
            "SELECT COUNT(*) FROM evento WHERE tipo_evento = 'QUEBRA_COLETA'"
        ).fetchone()[0]
        == 1
    )


def test_partes_fora_do_padrao_e_numero_repetido(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(
        '<p style="text-align: justify;">"Enunciado inventado número quatro',
        '<p>parágrafo a mais</p><p style="text-align: justify;">"Enunciado inventado número quatro',
    )
    site.trocar("SÚMULA N° 5 -", "SÚMULA Nº 2 -")
    resultado = stm.coletar(conexao, pasta, cliente, HOJE)
    tipos = sorted(
        t
        for (t,) in conexao.execute(
            "SELECT tipo_evento FROM evento WHERE tipo_evento IN ('QUEBRA_COLETA', 'DUPLICIDADE')"
        )
    )
    assert tipos == ["DUPLICIDADE", "QUEBRA_COLETA"]
    assert resultado["contagens"]["sumulas_lidas"] == 2


def test_pagina_sem_corpo_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar('<div itemprop="articleBody">', '<div class="outro">')
    with pytest.raises(stm.FonteInvalida):
        stm.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["enunciado"] == 0


def test_desafio_pula_a_fonte(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        stm.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["enunciado"] == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = stm.inspecionar(cliente)
    assert relatorio["sumulas"] == 4
    assert relatorio["ausentes"] == [3]
    assert relatorio["selos_do_artigo"] == ["Expirado"]
    assert len(relatorio["exemplos"]) == 3
    assert _contar(conexao)["enunciado"] == 0


def test_conversao_de_especie_stm() -> None:
    conversao = converter_especie("SUMULA", "STM")
    assert conversao.legal_case_type == "sumula"
    assert conversao.precedent_hierarchy is None
    assert conversao.motivo == "nível inexistente na escala do pandora_96"
