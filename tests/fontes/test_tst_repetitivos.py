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
from claw_precedentes.fontes import tst_repetitivos as rep

FIXTURES = Path(__file__).parents[1] / "fixtures" / "tst"
HOJE = date(2026, 11, 30)


class Site:
    def __init__(self) -> None:
        arquivos = {
            rep.URL_IRR: "irr_completa.html",
            rep.URL_VINCULANTES: "irr_vinculantes.html",
            rep.URL_IAC: "iac.html",
            rep.URL_IRDR: "irdr.html",
        }
        self.conteudo = {
            url: (FIXTURES / nome).read_text(encoding="utf-8") for url, nome in arquivos.items()
        }
        self.desafio = False

    def trocar(self, url: str, antes: str, depois: str) -> None:
        assert antes in self.conteudo[url]
        self.conteudo[url] = self.conteudo[url].replace(antes, depois, 1)

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        if self.desafio and not url.endswith("/robots.txt"):
            return httpx.Response(403, headers={"cf-mitigated": "challenge"})
        if url in self.conteudo:
            return httpx.Response(200, text=self.conteudo[url])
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


def test_contagens_saltos_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = rep.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao) == {
        "enunciado": 6,
        "versao_enunciado": 5,
        "evento": 6,
        "salto_numeracao": 1,
    }
    assert resultado["por_especie"]["TEMA_REPETITIVO"]["ausentes"] == [3]
    assert resultado["por_especie"]["TEMA_REPETITIVO"]["em_precedentes_vinculantes"] == 2
    assert resultado["contagens"]["temas_lidos"] == 6
    segunda = rep.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["evento"] == 6
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_irr_tese_e_questao_pela_lista_de_vinculantes(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    rep.coletar(conexao, pasta, cliente, HOJE)
    tipo, texto, campos = _versao(conexao, pasta, "TST:TEMA_REPETITIVO:1")
    assert tipo == "TESE"
    assert texto == (
        "1ª)\xa0Tese inventada um, primeira parte;\n\n\t\t\t2ª)\xa0segunda parte inventada."
    )
    assert campos["Último Movimento"] == "Transitado em Julgado"
    assert campos["Relator(a)"] == "Ministro Inventado Um"
    assert campos["url_tema"] == "https://www.tst.jus.br/documents/d/guest/irr001"
    assert campos["texto_em_precedentes_vinculantes"] is None
    tipo4, texto4, _ = _versao(conexao, pasta, "TST:TEMA_REPETITIVO:4")
    assert tipo4 == "QUESTAO"
    assert texto4 == "Questão inventada quatro: é válida a cláusula inventada?"
    um = _coleta(conexao, "TST:TEMA_REPETITIVO:1")
    assert um["situacao"] == "Precedente vinculante (lista oficial do TST)"
    assert um["situacao_convertida"] == "vigente"
    assert _coleta(conexao, "TST:TEMA_REPETITIVO:4")["situacao_convertida"] == "afetado"


def test_irr_divergencia_com_vinculantes_fica_registrada(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = rep.coletar(conexao, pasta, cliente, HOJE)
    _, texto, campos = _versao(conexao, pasta, "TST:TEMA_REPETITIVO:2")
    assert texto == "Tese inventada dois. ( Reafirmação da Súmula nº 1)"
    assert campos["texto_em_precedentes_vinculantes"] == (
        "Tese inventada dois. (Reafirmação da Súmula nº 1)"
    )
    assert resultado["contagens"]["textos_divergentes"] == 1


def test_iac_inadmitido_sem_texto_e_irdr(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resultado = rep.coletar(conexao, pasta, cliente, HOJE)
    assert _coleta(conexao, "TST:IAC:1") == {
        "situacao": "(Incidente inadmitido)",
        "situacao_convertida": None,
        "sem_texto": True,
    }
    tipo, texto, _ = _versao(conexao, pasta, "TST:IAC:2")
    assert (tipo, texto) == ("TESE", "Tese inventada do IAC dois.")
    assert _coleta(conexao, "TST:IAC:2")["situacao_convertida"] == "vigente"
    tipo_irdr, _, _ = _versao(conexao, pasta, "TST:IRDR:1")
    assert tipo_irdr == "QUESTAO"
    assert _coleta(conexao, "TST:IRDR:1")["situacao_convertida"] == "afetado"
    assert resultado["contagens"]["sem_texto"] == 1


def test_movimento_fora_da_tabela_vira_quebra_sem_repetir(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(rep.URL_IRDR, "Concluso ao Relator em 26/3/2024", "Concluso ao Relator em 1/1/2027")
    resultado = rep.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["erros"][0]["motivo"].startswith("Último Movimento fora da tabela")
    rep.coletar(conexao, pasta, cliente, HOJE)
    tipos = [r[0] for r in conexao.execute("SELECT tipo_evento FROM evento")]
    assert tipos.count("QUEBRA_COLETA") == 1
    assert "TST:IRDR:1" not in {r[0] for r in conexao.execute("SELECT external_id FROM enunciado")}


def test_tema_passa_de_questao_a_tese(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    rep.coletar(conexao, pasta, cliente, HOJE)
    site.trocar(rep.URL_IRR, "Questão inventada quatro: é válida a cláusula inventada?", "Tese 4.")
    site.trocar(
        rep.URL_VINCULANTES,
        "</tbody>",
        "<tr><td>4</td><td>x</td><td>Tese 4.</td>"
        "<td>Acórdão Publicado</td><td></td><td>y</td></tr></tbody>",
    )
    resultado = rep.coletar(conexao, pasta, cliente, HOJE)
    assert resultado["contagens"]["versoes_novas"] == 1
    assert resultado["contagens"]["mudancas_situacao"] == 1
    tipo, texto, _ = _versao(conexao, pasta, "TST:TEMA_REPETITIVO:4")
    assert (tipo, texto) == ("TESE", "Tese 4.")


def test_colunas_fora_do_padrao_param(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(rep.URL_IRR, "Tese/Questão Jurídica", "Tese")
    with pytest.raises(rep.FonteInvalida, match="colunas fora do padrão"):
        rep.coletar(conexao, pasta, cliente, HOJE)
    assert _contar(conexao)["enunciado"] == 0


def test_vinculante_fora_da_tabela_completa_para(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.trocar(rep.URL_VINCULANTES, ">2</a>", ">9</a>")
    with pytest.raises(rep.FonteInvalida, match=r"\['9'\]"):
        rep.coletar(conexao, pasta, cliente, HOJE)


def test_desafio_pula_a_fonte(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    site.desafio = True
    with pytest.raises(AcessoBloqueado):
        rep.coletar(conexao, pasta, cliente, HOJE)


def test_inspecionar_nao_grava(ambiente: Ambiente) -> None:
    conexao, _, _, cliente = ambiente
    relatorio = rep.inspecionar(cliente)
    assert relatorio["TEMA_REPETITIVO"]["tipos"] == {"TESE": 2, "QUESTAO": 1}
    assert relatorio["IAC"]["tipos"] == {"None": 1, "TESE": 1}
    assert _contar(conexao)["evento"] == 0
