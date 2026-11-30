import csv
import io
import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest

from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.config import Config
from claw_precedentes.fontes import stj_precedentes_qualificados as stj

FIXTURES = Path(__file__).parents[1] / "fixtures" / "stj"
BASE = "https://dadosabertos.web.stj.jus.br"
PAGINA = f"{BASE}/dataset/precedentes-qualificados/resource/"
DOWNLOAD = f"{BASE}/dataset/pacote-sintetico/resource/"
URL_NOVO = f"{DOWNLOAD}r-novo/download/temas.csv"
URL_ANTIGO = f"{DOWNLOAD}r-antigo/download/temas.csv"
HTML = {"Content-Type": "text/html; charset=utf-8"}


class Fonte:
    def __init__(self) -> None:
        self.csv = (FIXTURES / "Temas_amostra.csv").read_bytes()
        self.conjunto = (FIXTURES / "conjunto.html").read_text(encoding="utf-8")
        self.paginas = {
            f"{PAGINA}r-novo": (FIXTURES / "recurso_novo.html").read_text(encoding="utf-8"),
            f"{PAGINA}r-antigo": (FIXTURES / "recurso_antigo.html").read_text(encoding="utf-8"),
        }
        self.robots = "User-agent: *\nDisallow: /api/\nCrawl-Delay: 10\n"
        self.pedidos: list[str] = []

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if url == f"{BASE}/robots.txt":
            return httpx.Response(200, text=self.robots)
        if url == stj.URL_CONJUNTO:
            return httpx.Response(200, text=self.conjunto, headers=HTML)
        if url in self.paginas:
            return httpx.Response(200, text=self.paginas[url], headers=HTML)
        if url in (URL_NOVO, URL_ANTIGO):
            return httpx.Response(200, content=self.csv, headers={"Content-Type": "text/csv"})
        return httpx.Response(404)

    def trocar(self, antes: str, depois: str) -> None:
        self.csv = self.csv.replace(antes.encode("utf-8"), depois.encode("utf-8"), 1)


Ambiente = tuple[sqlite3.Connection, Path, Fonte, ClienteHttp]


@pytest.fixture
def ambiente(tmp_path: Path) -> Iterator[Ambiente]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    fonte = Fonte()
    config = Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    cliente = ClienteHttp(
        config, transporte=httpx.MockTransport(fonte.responder), dormir=lambda _: None
    )
    yield conexao, tmp_path, fonte, cliente
    cliente.fechar()
    conexao.close()


def _contar(conexao: sqlite3.Connection) -> dict[str, int]:
    return {
        t: conexao.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("enunciado", "versao_enunciado", "evento")
    }


def _tipos(conexao: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conexao.execute("SELECT tipo_evento FROM evento ORDER BY id")]


def test_primeira_e_segunda_coleta(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    resultado = stj.coletar(conexao, pasta, cliente)
    assert resultado["recurso"]["id"] == "r-novo"
    assert resultado["outros_recursos"] == ["r-antigo"]
    assert resultado["codificacao"] == "utf-8-sig"
    assert _contar(conexao) == {"enunciado": 6, "versao_enunciado": 6, "evento": 6}
    assert _tipos(conexao) == ["COLETA"] * 6
    ids = {r[0] for r in conexao.execute("SELECT external_id FROM enunciado")}
    assert ids == {
        "STJ:TEMA_REPETITIVO:1001",
        "STJ:TEMA_REPETITIVO:1002",
        "STJ:TEMA_REPETITIVO:1003",
        "STJ:IAC:7",
        "STJ:SIRDR:3",
        "STJ:CONTROVERSIA:45",
    }
    resultado2 = stj.coletar(conexao, pasta, cliente)
    assert _contar(conexao) == {"enunciado": 6, "versao_enunciado": 6, "evento": 6}
    assert resultado2["contagens"].get("enunciados_novos", 0) == 0
    capturas = conexao.execute("SELECT DISTINCT caminho_arquivo FROM captura").fetchall()
    assert len(capturas) == 4
    assert not [u for u in fonte.pedidos if "/api/" in u]


def test_txt_igual_ao_campo(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    stj.coletar(conexao, pasta, cliente)
    texto = fonte.csv.decode("utf-8")
    linhas = list(csv.DictReader(io.StringIO(texto, newline=""), delimiter=";"))
    for linha, ext in (
        (linhas[0], "STJ:TEMA_REPETITIVO:1001"),
        (linhas[1], "STJ:TEMA_REPETITIVO:1002"),
    ):
        versao = conexao.execute(
            "SELECT caminho_txt, texto_tipo, campos_fonte_json FROM versao_enunciado"
            " WHERE external_id = ?",
            (ext,),
        ).fetchone()
        campo = "teseFirmada" if versao[1] == "TESE" else "questaoSubmetidaAJulgamento"
        assert (pasta / versao[0]).read_bytes() == linha[campo].encode("utf-8")
        campos = json.loads(versao[2])
        assert campo not in campos
        assert campos["situacao"] == linha["situacao"]
    assert "\r\n" in linhas[0]["teseFirmada"]


def test_virgula_gera_versao(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    stj.coletar(conexao, pasta, cliente)
    fonte.trocar("Tese sintética A, com vírgula.", "Tese sintética A com vírgula.")
    stj.coletar(conexao, pasta, cliente)
    assert _contar(conexao)["versao_enunciado"] == 7
    assert _tipos(conexao)[6:] == ["NOVA_VERSAO_TEXTO"]


def test_situacao_gera_evento_sem_versao(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    stj.coletar(conexao, pasta, cliente)
    fonte.trocar(";Afetado;", ";Mérito julgado;")
    stj.coletar(conexao, pasta, cliente)
    assert _contar(conexao)["versao_enunciado"] == 6
    assert _tipos(conexao)[6:] == ["MUDANCA_SITUACAO"]
    dados = json.loads(
        conexao.execute("SELECT dados_json FROM evento ORDER BY id DESC LIMIT 1").fetchone()[0]
    )
    assert dados == {
        "situacao_anterior": "Afetado",
        "situacao_nova": "Mérito julgado",
        "situacao_convertida": None,
    }
    stj.coletar(conexao, pasta, cliente)
    assert len(_tipos(conexao)) == 7


def test_linha_quebrada_e_tipo_desconhecido(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.csv += b"7;Tema;99\r\n" + ("8;Outro;5" + ";" * 18 + "\r\n").encode()
    resultado = stj.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["linhas_com_erro"] == 2
    assert _tipos(conexao).count("QUEBRA_COLETA") == 2
    assert _contar(conexao)["enunciado"] == 6


def test_identificador_repetido(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.csv += ("9;Tema;1001" + ";" * 5 + "Q;T" + ";" * 12 + "\r\n").encode()
    stj.coletar(conexao, pasta, cliente)
    assert _tipos(conexao).count("DUPLICIDADE") == 1
    dados = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'DUPLICIDADE'"
        ).fetchone()[0]
    )
    assert dados["linha_mantida"] == 2
    assert dados["linha"] > dados["linha_mantida"]
    assert dados["campos"]["sequencialPrecedente"] == "9"
    assert dados["campos"]["numeroPrecedente"] == "1001"
    assert dados["campos"]["questaoSubmetidaAJulgamento"] == "Q"
    assert dados["campos"]["teseFirmada"] == "T"
    assert len(dados["campos"]) == 21


def test_recurso_escolhido(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    assert stj.coletar(conexao, pasta, cliente, "r-antigo")["recurso"]["id"] == "r-antigo"
    with pytest.raises(stj.FonteInvalida):
        stj.coletar(conexao, pasta, cliente, "inexistente")
    fases = [r[0] for r in conexao.execute("SELECT fase FROM execucao_evento ORDER BY id")]
    assert fases[-1] == "ERRO"


def test_inspecionar(ambiente: Ambiente) -> None:
    _, _, _, cliente = ambiente
    relatorio = stj.inspecionar(cliente)
    assert [r["id"] for r in relatorio["recursos"]] == ["r-novo", "r-antigo"]
    assert relatorio["escolhido"] == "r-novo"
    assert relatorio["recursos"][1]["atualizado_em"] == "13 de novembro de 2026"
    assert relatorio["recursos"][0]["linhas"] == 6
    assert relatorio["recursos"][0]["tipoPrecedente"]["Tema"] == 3


def test_decodifica_cp1252() -> None:
    texto, codificacao = stj.decodificar("ação".encode("cp1252"))
    assert (texto, codificacao) == ("ação", "cp1252")


@pytest.mark.parametrize(
    ("tipo", "especie"),
    [
        ("Tema", "TEMA_REPETITIVO"),
        ("IAC", "IAC"),
        ("Controvérsia", "CONTROVERSIA"),
        ("PUIL", "PUIL"),
        ("Desconhecido", None),
    ],
)
def test_especie(tipo: str, especie: str | None) -> None:
    assert stj.especie_de(tipo) == especie


def _recurso(
    rid: str, data: date | None, url: str | None = "https://x.invalid/t.csv"
) -> stj.Recurso:
    return stj.Recurso(rid, "Temas.csv", url, None, None, data)


def test_recursos_da_pagina() -> None:
    html = (FIXTURES / "conjunto.html").read_text(encoding="utf-8")
    recursos = stj.recursos_da_pagina(html, stj.URL_CONJUNTO)
    assert [r.nome for r in recursos] == [
        "dicionario-temas.csv",
        "Temas.csv",
        "dicionario-processos.csv",
        "Processos.csv",
        "Temas.csv",
        "Processos.csv",
    ]
    temas = stj.recursos_temas(recursos)
    assert [r.id for r in temas] == ["r-novo", "r-antigo"]
    assert temas[0].url_download == URL_NOVO
    assert temas[0].url_pagina == f"{PAGINA}r-novo"


def test_pagina_sem_recursos() -> None:
    assert stj.recursos_da_pagina("<html><body><p>mudou</p></body></html>", BASE) == []
    with pytest.raises(stj.FonteInvalida):
        stj.recursos_temas([])


def test_data_da_pagina_recurso() -> None:
    html = (FIXTURES / "recurso_novo.html").read_text(encoding="utf-8")
    assert stj.data_da_pagina_recurso(html) == ("30 de novembro de 2026", date(2026, 11, 30))
    assert stj.data_da_pagina_recurso("<table></table>") == (None, None)


@pytest.mark.parametrize(
    ("texto", "data"),
    [
        ("1 de março de 2025", date(2025, 3, 1)),
        ("  13 de Novembro de 2026 ", date(2026, 11, 13)),
        ("31 de fevereiro de 2026", None),
        ("November 30, 2026", None),
        ("30/11/2026", None),
    ],
)
def test_converter_data(texto: str, data: date | None) -> None:
    assert stj.converter_data(texto) == data


def test_escolher() -> None:
    novo = _recurso("a", date(2026, 11, 30))
    antigo = _recurso("b", date(2026, 11, 13))
    assert stj.escolher([antigo, novo], None).id == "a"
    assert stj.escolher([novo, antigo], "b").id == "b"
    assert stj.escolher([_recurso("c", None)], None).id == "c"
    with pytest.raises(stj.FonteInvalida, match="mesma data"):
        stj.escolher([novo, _recurso("d", date(2026, 11, 30))], None)
    with pytest.raises(stj.FonteInvalida, match="ausente"):
        stj.escolher([novo, _recurso("e", None)], None)
    with pytest.raises(stj.FonteInvalida, match="download"):
        stj.escolher([_recurso("f", None, None)], None)
    assert stj.escolher([novo, _recurso("g", date(2027, 1, 1), None)], None).id == "a"


def _ultimo_erro(conexao: sqlite3.Connection) -> tuple[str, str]:
    linha = conexao.execute(
        "SELECT fase, erro FROM execucao_evento ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return linha[0], linha[1]


def test_empate_nao_adivinha(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.paginas[f"{PAGINA}r-antigo"] = fonte.paginas[f"{PAGINA}r-novo"]
    with pytest.raises(stj.FonteInvalida, match="--recurso"):
        stj.coletar(conexao, pasta, cliente)
    assert _ultimo_erro(conexao)[0] == "ERRO"
    assert _contar(conexao)["enunciado"] == 0
    assert stj.coletar(conexao, pasta, cliente, "r-antigo")["recurso"]["id"] == "r-antigo"


def test_robots_proibe_fonte_pulada(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.robots = "User-agent: *\nDisallow: /dataset/\n"
    with pytest.raises(AcessoProibido):
        stj.coletar(conexao, pasta, cliente)
    fase, erro = _ultimo_erro(conexao)
    assert fase == "ERRO"
    assert erro.startswith("fonte pulada: AcessoProibido: ")
    assert fonte.pedidos == [f"{BASE}/robots.txt"]


def test_pagina_ausente_vira_falha_de_acesso(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    del fonte.paginas[f"{PAGINA}r-novo"]
    with pytest.raises(FalhaDeAcesso, match="HTTP 404"):
        stj.coletar(conexao, pasta, cliente)
    assert _ultimo_erro(conexao)[1].startswith("fonte pulada: FalhaDeAcesso: ")


def test_fonte_ganha_linha_quando_endereco_muda(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json)"
        " VALUES ('2026-11-29T00:00:00Z', 't', ?, 'STJ', 'd', 'CSV', ?, '{}')",
        (stj.FONTE_ID, json.dumps({"package_show": "https://x.invalid/api/"})),
    )
    conexao.commit()
    stj.coletar(conexao, pasta, cliente)
    stj.coletar(conexao, pasta, cliente)
    enderecos = [
        json.loads(r[0]) for r in conexao.execute("SELECT enderecos_json FROM fonte ORDER BY id")
    ]
    assert enderecos == [
        {"package_show": "https://x.invalid/api/"},
        {"conjunto": stj.URL_CONJUNTO},
    ]


def _com_virgula(conteudo: bytes) -> bytes:
    texto = conteudo.decode("utf-8")
    linhas = list(csv.reader(io.StringIO(texto, newline=""), delimiter=";"))
    saida = io.StringIO(newline="")
    csv.writer(saida, delimiter=",", lineterminator="\r\n").writerows(linhas)
    return saida.getvalue().encode("utf-8")


def test_csv_com_virgula(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.csv = _com_virgula(fonte.csv)
    resultado = stj.coletar(conexao, pasta, cliente)
    assert resultado["separador"] == ","
    assert _contar(conexao) == {"enunciado": 6, "versao_enunciado": 6, "evento": 6}
    campos = json.loads(
        conexao.execute("SELECT campos_fonte_json FROM versao_enunciado LIMIT 1").fetchone()[0]
    )
    assert campos["_separador"] == ","
    assert campos["_codificacao"] == "utf-8-sig"
    assert stj.inspecionar(cliente)["recursos"][0]["separador"] == ","


def test_separador_ponto_e_virgula_registrado(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    assert stj.coletar(conexao, pasta, cliente)["separador"] == ";"
    campos = json.loads(
        conexao.execute("SELECT campos_fonte_json FROM versao_enunciado LIMIT 1").fetchone()[0]
    )
    assert campos["_separador"] == ";"


@pytest.mark.parametrize(
    ("texto", "separador"),
    [
        ("sequencialPrecedente,tipoPrecedente,numeroPrecedente,x\r\n1,Tema,2,a;b\r\n", ","),
        ("sequencialPrecedente;tipoPrecedente;numeroPrecedente;x\r\n1;Tema;2;a,b\r\n", ";"),
    ],
)
def test_detectar_separador(texto: str, separador: str) -> None:
    assert stj.detectar_separador(texto) == separador


@pytest.mark.parametrize(
    "texto",
    [
        "sequencialPrecedente\ttipoPrecedente\tnumeroPrecedente\r\n",
        "sequencialPrecedente,tipoPrecedente,outro\r\n",
        "",
    ],
)
def test_separador_sem_cabecalho_esperado(texto: str) -> None:
    with pytest.raises(stj.FonteInvalida, match="separador"):
        stj.detectar_separador(texto)


def test_cabecalho_errado_nao_grava(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.csv = fonte.csv.replace(b";", b"\t")
    with pytest.raises(stj.FonteInvalida):
        stj.coletar(conexao, pasta, cliente)
    assert _contar(conexao) == {"enunciado": 0, "versao_enunciado": 0, "evento": 0}
    assert _ultimo_erro(conexao)[0] == "ERRO"


def _eventos(conexao: sqlite3.Connection, tipo: str) -> list[dict[str, object]]:
    return [
        json.loads(r[0])
        for r in conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = ? ORDER BY id", (tipo,)
        )
    ]


def test_eventos_de_erro_nao_se_repetem(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.csv += b"7;Tema;99\r\n" + ("8;Outro;5" + ";" * 18 + "\r\n").encode()
    fonte.csv += ("9;Tema;1001" + ";" * 5 + "Q;T" + ";" * 12 + "\r\n").encode()
    primeira = stj.coletar(conexao, pasta, cliente)
    assert primeira["contagens"]["eventos_erro_novos"] == 3
    total = conexao.execute("SELECT COUNT(*) FROM evento").fetchone()[0]
    segunda = stj.coletar(conexao, pasta, cliente)
    assert segunda["contagens"]["linhas_com_erro"] == 3
    assert segunda["contagens"].get("eventos_erro_novos", 0) == 0
    assert conexao.execute("SELECT COUNT(*) FROM evento").fetchone()[0] == total
    for dados in _eventos(conexao, "QUEBRA_COLETA") + _eventos(conexao, "DUPLICIDADE"):
        assert str(dados["sha256_linha"]).startswith("sha256:")


def test_evento_de_erro_novo_quando_linha_muda(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    fonte.csv += ("8;Outro;5" + ";" * 18 + "\r\n").encode()
    stj.coletar(conexao, pasta, cliente)
    fonte.trocar("8;Outro;5", "8;Outro;6")
    resultado = stj.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["eventos_erro_novos"] == 1
    linhas = [d["linha"] for d in _eventos(conexao, "QUEBRA_COLETA")]
    assert len(linhas) == 2
    assert linhas[0] == linhas[1]


def test_evento_de_erro_novo_quando_numero_da_linha_muda(ambiente: Ambiente) -> None:
    conexao, pasta, fonte, cliente = ambiente
    quebrada = ("8;Outro;5" + ";" * 18 + "\r\n").encode()
    original = fonte.csv
    fonte.csv = original + quebrada
    stj.coletar(conexao, pasta, cliente)
    fonte.csv = original + b"\r\n" + quebrada
    resultado = stj.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["eventos_erro_novos"] == 1


def test_impressao_da_linha() -> None:
    a = stj.Linha(2, {"x": "1", "y": "2"}, None, ("1", "2"))
    b = stj.Linha(9, {"y": "2", "x": "1"}, None, ("1", "2"))
    c = stj.Linha(2, {"x": "1", "y": "3"}, None, ("1", "3"))
    d = stj.Linha(2, None, "3 campos, esperado 2", ("1", "2", "3"))
    assert a.impressao() == b.impressao()
    assert a.impressao() != c.impressao()
    assert d.impressao() != a.impressao()
