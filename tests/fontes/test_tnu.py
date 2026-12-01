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
from claw_precedentes.fontes import tnu_sumulas as sumulas
from claw_precedentes.fontes import tnu_temas as temas
from claw_precedentes.vocabulario import converter_especie

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tnu"
HOJE = date(2026, 12, 1)
LATIN1 = "text/html; charset=iso-8859-1"


class Site:
    def __init__(self) -> None:
        self.paginas: dict[str, tuple[str, str]] = {
            sumulas.URL_LISTA: (_ler("lista.html"), LATIN1),
        }
        for n in (1, 2, 4):
            self.paginas[sumulas.url_da_sumula(n)] = (_ler(f"sumula_{n}.html"), LATIN1)
        self.desafio = False
        self.pedidos: list[str] = []

    def temas(self) -> None:
        utf8 = "text/html; charset=utf-8"
        self.paginas[temas.url_da_pagina(0)] = (_ler("temas_0.html"), utf8)
        self.paginas[temas.url_da_pagina(2)] = (_ler("temas_2.html"), utf8)

    def trocar(self, url: str, antes: str, depois: str) -> None:
        conteudo, tipo = self.paginas[url]
        assert antes in conteudo
        self.paginas[url] = (conteudo.replace(antes, depois, 1), tipo)

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url in self.paginas:
            conteudo, tipo = self.paginas[url]
            codificacao = "latin-1" if "iso-8859-1" in tipo else "utf-8"
            return httpx.Response(
                200, content=conteudo.encode(codificacao), headers={"content-type": tipo}
            )
        return httpx.Response(404)


def _ler(nome: str) -> str:
    return (FIXTURES / nome).read_text(encoding="utf-8")


Ambiente = tuple[sqlite3.Connection, Path, Site, ClienteHttp]


@pytest.fixture
def ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Ambiente]:
    monkeypatch.setattr(temas, "TAMANHO_PAGINA", 2)
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    site = Site()
    site.temas()
    config = Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    cliente = ClienteHttp(
        config, transporte=httpx.MockTransport(site.responder), dormir=lambda _: None
    )
    yield conexao, tmp_path, site, cliente
    cliente.fechar()
    conexao.close()


def _contar(conexao: sqlite3.Connection, prefixo: str) -> dict[str, int]:
    return {
        "enunciado": conexao.execute(
            "SELECT COUNT(*) FROM enunciado WHERE external_id LIKE ?", (prefixo + "%",)
        ).fetchone()[0],
        "versao_enunciado": conexao.execute(
            "SELECT COUNT(*) FROM versao_enunciado WHERE external_id LIKE ?", (prefixo + "%",)
        ).fetchone()[0],
        "evento": conexao.execute("SELECT COUNT(*) FROM evento").fetchone()[0],
        "salto_numeracao": conexao.execute("SELECT COUNT(*) FROM salto_numeracao").fetchone()[0],
    }


def _versao(
    conexao: sqlite3.Connection, pasta: Path, external_id: str
) -> tuple[str, str, dict[str, object]]:
    tipo, caminho, campos = conexao.execute(
        "SELECT texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = ? ORDER BY id DESC",
        (external_id,),
    ).fetchone()
    return tipo, (pasta / caminho).read_bytes().decode("utf-8"), json.loads(campos)


def _coleta(conexao: sqlite3.Connection, external_id: str) -> dict[str, object]:
    dados: dict[str, object] = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA'",
            (external_id,),
        ).fetchone()[0]
    )
    return dados


def test_separar_nota_e_marcas() -> None:
    assert sumulas.separar_nota("Texto. (A Turma Nacional de Uniformização, decidiu).") == (
        "Texto.",
        "(A Turma Nacional de Uniformização, decidiu).",
    )
    assert sumulas.separar_nota("Texto (CANCELAMENTO: nota).") == ("Texto", "(CANCELAMENTO: nota).")
    assert sumulas.separar_nota("Texto. CANCELAMENTO: nota (x).") == (
        "Texto.",
        "CANCELAMENTO: nota (x).",
    )
    assert sumulas.separar_nota("Texto com (parêntese) comum.") == (
        "Texto com (parêntese) comum.",
        None,
    )
    linhas = ("DJ DATA:01/01/2001", "(CANCELADA EM 1/2/2003)", "CANCELADA EM:3/4/2005", "PG: 1")
    assert sumulas.marcas_de_situacao(linhas) == (
        "(CANCELADA EM 1/2/2003)",
        "CANCELADA EM:3/4/2005",
    )


def test_sumulas_contagens_saltos_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    resultado = sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao, "TNU:SUMULA") == {
        "enunciado": 3,
        "versao_enunciado": 3,
        "evento": 3,
        "salto_numeracao": 1,
    }
    assert resultado["saltos_novos"] == [3]
    assert resultado["divergencias_lista_pagina"] == []
    assert resultado["situacao"] == {
        "ALTERADA NA SESSÃO DE 2.2.2019": 1,
        sumulas.SITUACAO_SEM_MARCA: 1,
        "(CANCELADA EM 03/04/2021)": 1,
    }
    assert not any("PHPSESSID" in u for u in site.pedidos)
    segunda = sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao, "TNU:SUMULA")["evento"] == 3
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_sumulas_texto_nota_e_campos(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    sumulas.coletar(conexao, pasta, cliente, HOJE)
    tipo, texto, campos = _versao(conexao, pasta, "TNU:SUMULA:4")
    assert tipo == "ENUNCIADO"
    assert texto == "Enunciado inventado quatro, sem efeito"
    assert str(campos["nota_julgamento"]).startswith("(CANCELAMENTO: Julgando")
    assert campos["marcas_de_situacao"] == ["(CANCELADA EM 03/04/2021)"]
    assert campos["pagina:Precedentes"] == (
        "PEDILEF n. 0000000-00.2000.4.00.0000. Julgamento 01/01/2000"
    )
    assert campos["pagina:Órgão Julgador"] == "TURMA DE EXEMPLO"
    assert campos["texto_lista_igual"] is True
    _, dois, _ = _versao(conexao, pasta, "TNU:SUMULA:2")
    assert dois == "Enunciado inventado dois."
    _, um, _ = _versao(conexao, pasta, "TNU:SUMULA:1")
    assert um == "Enunciado inventado um, sobre regra de exemplo."
    assert _coleta(conexao, "TNU:SUMULA:4")["situacao_convertida"] == "cancelado"
    assert _coleta(conexao, "TNU:SUMULA:1")["situacao_convertida"] == "alterado"
    assert _coleta(conexao, "TNU:SUMULA:2")["situacao_convertida"] == "vigente"


def test_sumulas_divergencia_lista_pagina_vale_a_pagina(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(sumulas.URL_LISTA, "Enunciado inventado dois.", "Enunciado diferente dois.")
    site.trocar(sumulas.url_da_sumula(1), "regra de exemplo", "regra  de\xa0exemplo")
    resultado = sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["divergencias_lista_pagina"] == [2]
    assert resultado["diferencas_so_de_espacos"] == [1]
    _, texto, campos = _versao(conexao, pasta, "TNU:SUMULA:2")
    assert texto == "Enunciado inventado dois."
    assert campos["texto_lista_igual"] is False


def test_sumulas_pagina_fora_do_padrao_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(sumulas.url_da_sumula(2), ">Enunciado<", ">Texto<")
    resultado = sumulas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert (
        conexao.execute(
            "SELECT COUNT(*) FROM evento WHERE tipo_evento = 'QUEBRA_COLETA'"
        ).fetchone()[0]
        == 1
    )
    assert _contar(conexao, "TNU:SUMULA")["enunciado"] == 2


def test_temas_paginacao_tese_questao_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    resultado = temas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["paginas"] == 2
    assert resultado["tipos_texto"] == {"TESE": 2, "QUESTAO": 1}
    assert resultado["saltos_novos"] == [3]
    assert _contar(conexao, "TNU:TEMA_REPETITIVO")["enunciado"] == 3
    tipo, texto, campos = _versao(conexao, pasta, "TNU:TEMA_REPETITIVO:1")
    assert tipo == "TESE"
    assert texto == "A tese inventada um\xa0vale.\nSegundo parágrafo."
    assert campos["ramo_do_direito"] == "DIREITO DE EXEMPLO"
    assert campos["processos"] == [
        {
            "Processo": "PEDILEF 0001/ XX",
            "Decisão de afetação": "01/01/2010",
            "Relator (a)": "Juiz Federal Inventado",
            "Julgado em": "02/02/2011",
            "Acórdão publicado em": "03/03/2011",
            "Trânsito em julgado": "04/04/2011",
        }
    ]
    tipo, texto, campos = _versao(conexao, pasta, "TNU:TEMA_REPETITIVO:2")
    assert tipo == "QUESTAO"
    assert texto == "Saber se a questão inventada dois procede."
    assert campos["rotulados"] == {
        "Questão submetida a julgamento": "Saber se a questão inventada dois procede.",
        "Tese firmada": "",
        "Entendimento anterior": "Entendimento antigo inventado.",
    }
    assert _coleta(conexao, "TNU:TEMA_REPETITIVO:2")["situacao_convertida"] == "afetado"
    assert _coleta(conexao, "TNU:TEMA_REPETITIVO:4")["situacao_convertida"] == "cancelado"
    segunda = temas.coletar(conexao, pasta, cliente, HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_temas_questao_passa_a_tese(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    temas.coletar(conexao, pasta, cliente, HOJE)
    url = temas.url_da_pagina(0)
    site.trocar(url, '<td class="tg-yw4l" colspan="6"></td>', '<td colspan="6">Tese nova.</td>')
    site.trocar(url, "Em Julgamento", "Julgado")
    segunda = temas.coletar(conexao, pasta, cliente, HOJE)
    assert segunda["contagens"]["versoes_novas"] == 1
    assert segunda["contagens"]["mudancas_situacao"] == 1
    tipo, texto, _ = _versao(conexao, pasta, "TNU:TEMA_REPETITIVO:2")
    assert (tipo, texto) == ("TESE", "Tese nova.")


def test_temas_tabela_fora_do_padrao_vira_quebra(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(temas.url_da_pagina(2), "Situação do tema", "Estado")
    resultado = temas.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_com_erro"] == 1
    assert _contar(conexao, "TNU:TEMA_REPETITIVO")["enunciado"] == 2


def test_desafio_pula_as_fontes(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        sumulas.coletar(conexao, pasta, cliente, HOJE)
    with pytest.raises(AcessoBloqueado):
        temas.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao, "TNU")["enunciado"] == 0


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = sumulas.inspecionar(cliente)
    assert relatorio["itens"] == 3
    assert relatorio["ausentes"] == [3]
    assert temas.inspecionar(cliente)["temas"] == 2
    assert _contar(conexao, "TNU")["enunciado"] == 0


def test_conversao_de_especie_tnu() -> None:
    assert converter_especie("SUMULA", "TNU").precedent_hierarchy == "9_Sumula_TNU"
    tema = converter_especie("TEMA_REPETITIVO", "TNU")
    assert tema.legal_case_type == "tese"
    assert tema.precedent_hierarchy is None
    assert tema.motivo == "nível inexistente na escala do pandora_96"


def test_questoes_de_ordem(ambiente: Ambiente) -> None:
    from claw_precedentes.fontes import tnu_questoes_ordem as qo

    conexao, pasta, site, cliente = ambiente
    site.paginas[qo.URL_LISTA] = (_ler("questoes.html"), LATIN1)
    resultado = qo.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["itens_lidos"] == 2
    caminho, campos = conexao.execute(
        "SELECT caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TNU:ENUNCIADO:QO:2'"
    ).fetchone()
    assert (pasta / caminho).read_text(encoding="utf-8") == "Texto inventado dois (PUIL/STJ)."
    assert json.loads(campos)["nota_julgamento"].startswith("Aprovada, a alteração")
    assert _coleta(conexao, "TNU:ENUNCIADO:QO:2")["situacao_convertida"] == "alterado"
    assert qo.separar_nota("Texto. (Aprovada na sessão).") == ("Texto.", "(Aprovada na sessão).")
    assert qo.separar_nota("Sem nota.") == ("Sem nota.", None)
    segunda = qo.coletar(conexao, pasta, cliente, HOJE)
    assert segunda["contagens"].get("versoes_novas", 0) == 0
