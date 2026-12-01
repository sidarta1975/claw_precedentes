import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest

from claw_precedentes import registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import pangea

FIXTURES = Path(__file__).parents[1] / "fixtures" / "pangea"
HOJE = date(2026, 12, 1)


class Site:
    def __init__(self) -> None:
        self.respostas = {
            ("TRT2", "IRDR"): (FIXTURES / "irdr.json").read_text(encoding="utf-8"),
            ("TRT4", "SUM"): (FIXTURES / "sum_trt4.json").read_text(encoding="utf-8"),
        }
        self.corpos: list[dict[str, object]] = []

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        if str(pedido.url).endswith("/robots.txt"):
            return httpx.Response(200, text="<!DOCTYPE html><html></html>")
        if str(pedido.url) != pangea.URL_PESQUISA or pedido.method != "POST":
            return httpx.Response(404)
        corpo = json.loads(pedido.content)
        self.corpos.append(corpo)
        filtro = corpo["filtro"]
        chave = (filtro["orgaos"][0], filtro["especies"][0])
        return httpx.Response(
            200,
            content=self.respostas[chave].encode(),
            headers={"content-type": "application/json"},
        )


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


def test_config() -> None:
    config = pangea.ConfigPangea("TRT2", "TJP")
    assert (config.tribunal, config.especie, config.fonte_id) == (
        "TRT02",
        "TESE",
        "pangea-trt2-tjp",
    )
    assert pangea.ConfigPangea("TRT4", "SUM").fonte_oficial == "trt4-sumulas"


def test_irdr(ambiente: Ambiente) -> None:
    conexao, pasta, site, cliente = ambiente
    resultado = pangea.coletar(conexao, pasta, cliente, pangea.ConfigPangea("TRT2", "IRDR"), HOJE)
    assert site.corpos[0]["filtro"]["resultadoCompleto"] is True  # type: ignore[index]
    assert resultado["saltos_novos"] == [2]
    assert resultado["contagens"]["sem_texto"] == 1
    tipo, caminho, campos = conexao.execute(
        "SELECT texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TRT02:IRDR:1'"
    ).fetchone()
    assert tipo == "TESE"
    assert (pasta / caminho).read_text(encoding="utf-8") == "Processo 0000001\n\nTese inventada um."
    dados = json.loads(campos)
    assert dados["origem"] == pangea.ORIGEM
    assert "highlight" not in dados["documento_pangea"]
    tipo, caminho, _ = conexao.execute(
        "SELECT texto_tipo, caminho_txt, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = 'TRT02:IRDR:3'"
    ).fetchone()
    assert (tipo, (pasta / caminho).read_text(encoding="utf-8")) == (
        "QUESTAO",
        "Questão inventada três.",
    )
    segunda = pangea.coletar(conexao, pasta, cliente, pangea.ConfigPangea("TRT2", "IRDR"), HOJE)
    for chave in ("enunciados_novos", "versoes_novas", "saltos_novos", "mudancas_situacao"):
        assert segunda["contagens"].get(chave, 0) == 0


def test_fonte_oficial_prevalece_e_divergencia(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    conexao.execute(
        "INSERT INTO captura (criado_em, fonte_id, url, sha256_bytes, tamanho_bytes,"
        " caminho_arquivo, execucao_id) VALUES ('2026-12-01T00:00:00Z', 'trt4-sumulas',"
        " 'https://exemplo.invalid/', 'sha256:0', 0, 'x', 'exec')"
    )
    captura = int(conexao.execute("SELECT max(id) FROM captura").fetchone()[0])
    for numero, texto in (("1", "Texto oficial um."), ("2", "Texto oficial dois.")):
        registro.registrar_versao(
            conexao,
            pasta,
            registro.Enunciado(f"TRT04:SUMULA:{numero}", "TRT04", "SUMULA", None, numero, "x"),
            texto,
            "ENUNCIADO",
            {},
            captura,
            "exec",
            situacao="Sem marca de situação na página do TRT4",
        )
    config = pangea.ConfigPangea("TRT4", "SUM")
    resultado = pangea.coletar(conexao, pasta, cliente, config, HOJE)
    assert resultado["divergencias"] == ["TRT04:SUMULA:2"]
    assert resultado["contagens"]["conferidos_iguais"] == 1
    assert conexao.execute("SELECT COUNT(*) FROM versao_enunciado").fetchone()[0] == 2
    pangea.coletar(conexao, pasta, cliente, config, HOJE)
    assert (
        conexao.execute("SELECT COUNT(*) FROM evento WHERE tipo_evento = 'DIVERGENCIA'").fetchone()[
            0
        ]
        == 1
    )


def test_total_que_nao_bate_para() -> None:
    with pytest.raises(pangea.FonteInvalida):
        pangea.ler_resposta({"total": 2, "resultados": []}, pangea.ConfigPangea("TRT2", "IRDR"))
