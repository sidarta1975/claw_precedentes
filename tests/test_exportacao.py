import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from claw_precedentes import execucao, exportacao, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar

AGORA = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
EXEMPLO = Path(__file__).parent / "fixtures" / "exportacao" / "exemplo_canonico.json"


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[tuple[sqlite3.Connection, Path]]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    exec_id = execucao.iniciar(conexao, "coleta", "fonte-teste")
    pedido = httpx.Request("GET", "https://exemplo.invalid/pagina")
    resposta = httpx.Response(200, content=b"<html>pagina inventada</html>", request=pedido)
    captura = guardar(conexao, tmp_path, "fonte-teste", str(pedido.url), resposta, exec_id)
    sumula = registro.Enunciado("STJ:SUMULA:1", "STJ", "SUMULA", None, "1", "fonte-teste")
    registro.registrar_versao(
        conexao,
        tmp_path,
        sumula,
        "Texto errado.",
        "ENUNCIADO",
        {"a": 1},
        captura.id,
        exec_id,
        situacao="Sem marca",
    )
    registro.registrar_versao(
        conexao,
        tmp_path,
        sumula,
        "Texto certo.",
        "ENUNCIADO",
        {"a": 2},
        captura.id,
        exec_id,
        situacao="CANCELADA",
    )
    errada, certa = [r[0] for r in conexao.execute("SELECT id FROM versao_enunciado ORDER BY id")]
    registro.marcar_erro_de_extracao(conexao, errada, certa, exec_id)
    tema = registro.Enunciado("STF:TEMA_RG:2", "STF", "TEMA_RG", None, "2", "fonte-teste")
    registro.registrar_versao(
        conexao,
        tmp_path,
        tema,
        "Tese inventada.",
        "TESE",
        {},
        captura.id,
        exec_id,
        situacao="Situação inventada",
    )
    controversia = registro.Enunciado(
        "STJ:CONTROVERSIA:3", "STJ", "CONTROVERSIA", None, "3", "fonte-teste"
    )
    registro.registrar_versao(
        conexao, tmp_path, controversia, "Questão.", "QUESTAO", {}, captura.id, exec_id
    )
    sem_texto = registro.Enunciado("STJ:SUMULA:4", "STJ", "SUMULA", None, "4", "fonte-teste")
    registro.registrar_sem_texto(conexao, sem_texto, captura.id, exec_id, situacao="REVOGADA")
    conexao.commit()
    yield conexao, tmp_path
    conexao.close()


def test_canonico_ignora_versao_errada(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    linhas = {x["external_id"]: x for x in exportacao.linhas_canonicas(conexao, pasta)}
    sumula = linhas["STJ:SUMULA:1"]
    assert sumula["texto"] == "Texto certo."
    assert len(sumula["versoes"]) == 1
    assert sumula["situacao"]["literal"] == "CANCELADA"
    assert sumula["pandora"]["legal_case_type"] == "sumula"
    assert linhas["STJ:SUMULA:4"]["texto"] is None
    assert {"campo": "main_text", "motivo": "a fonte mostra o enunciado sem texto"} in linhas[
        "STJ:SUMULA:4"
    ]["perdas"]
    assert linhas["STJ:CONTROVERSIA:3"]["pandora"]["legal_case_type"] is None


def test_exemplo_do_contrato_tem_as_mesmas_chaves(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    exemplo = json.loads(EXEMPLO.read_text(encoding="utf-8"))
    for linha in exportacao.linhas_canonicas(conexao, pasta):
        assert set(linha) == set(exemplo)
        assert set(linha["situacao"]) == set(exemplo["situacao"])
        assert set(linha["pandora"]) == set(exemplo["pandora"])
        if linha["versoes"]:
            assert set(linha["versoes"][0]) == set(exemplo["versoes"][0])
            assert set(linha["origem"]) == set(exemplo["origem"])


def test_exportar_canonico_registra_entrega(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    antes = conexao.execute("SELECT COUNT(*) FROM versao_enunciado").fetchone()[0]
    resultado = exportacao.exportar_canonico(conexao, pasta, AGORA)
    assert resultado.caminho.name == "canonico_20261201-120000.jsonl"
    assert len(resultado.caminho.read_text(encoding="utf-8").splitlines()) == 4
    assert resultado.contagens["contagens"]["enunciados"] == 4
    entrega = conexao.execute("SELECT consumidor, caminho_saida FROM entrega").fetchone()
    assert tuple(entrega) == ("canonico", "exportacoes/canonico_20261201-120000.jsonl")
    assert conexao.execute("SELECT COUNT(*) FROM versao_enunciado").fetchone()[0] == antes
    with pytest.raises(exportacao.ExportacaoRecusada):
        exportacao.exportar_canonico(conexao, pasta, AGORA)


def test_exportar_pandora(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    resultado = exportacao.exportar_pandora(conexao, pasta, AGORA)
    arquivos = sorted((resultado.caminho / "raw" / "legal_case").iterdir())
    assert [a.name.rsplit("_v", 1)[0] for a in arquivos] == ["STF_TEMA_RG_2", "STJ_SUMULA_1"]
    tema = arquivos[0].read_text(encoding="utf-8")
    assert tema.startswith('---\ncourt_name: "STF"\nlegal_case_type: "tese"\n')
    assert 'binding_thesis_text: "Tese inventada."' in tema
    assert 'external_source: "claw_precedentes"' in tema
    assert tema.endswith("---\nTese inventada.\n")
    sumula = arquivos[1].read_text(encoding="utf-8")
    assert 'precedent_status_source: "CANCELADA"' in sumula
    assert "document_category" not in sumula and "document_id" not in sumula
    nao = resultado.contagens["nao_exportados"]
    assert nao == {"STJ:CONTROVERSIA sem legal_case_type": 1, "sem texto": 1}
