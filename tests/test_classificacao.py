import json
import sqlite3
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest

from claw_precedentes import classificacao, execucao, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.comum.llm.falso import ProvedorFalso
from claw_precedentes.ia import porteiro

TEXTO = "É devido o adicional noturno ao servidor público. Texto inventado."


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[tuple[sqlite3.Connection, Path, str]]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    exec_id = execucao.iniciar(conexao, "coleta", "fonte-teste")
    pedido = httpx.Request("GET", "https://exemplo.invalid/p")
    resposta = httpx.Response(200, content=b"x", request=pedido)
    captura = guardar(conexao, tmp_path, "fonte-teste", str(pedido.url), resposta, exec_id)
    enunciado = registro.Enunciado("TJSC:SUMULA:1", "TJSC", "SUMULA", None, "1", "fonte-teste")
    registro.registrar_versao(
        conexao, tmp_path, enunciado, TEXTO, "ENUNCIADO", {}, captura.id, exec_id
    )
    conexao.commit()
    yield conexao, tmp_path, exec_id
    conexao.close()


def _resposta(**campos: object) -> str:
    base: dict[str, object] = {
        "legal_category_1": "publico",
        "legal_category_2": ["administrativo"],
        "trecho": "É devido o adicional noturno ao servidor público.",
        "confianca": 0.9,
    }
    base.update(campos)
    return json.dumps(base, ensure_ascii=False)


def test_classificacao_valida_grava(banco: tuple[sqlite3.Connection, Path, str]) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    provedor = ProvedorFalso([_resposta()], identificador="ollama:falso")
    resultado = classificacao.classificar(conexao, provedor, alvo, exec_id)
    assert resultado is not None and resultado.categorias_2 == ["administrativo"]
    linha = conexao.execute(
        "SELECT modelo, prompt_versao, confianca, campos_json FROM classificacao"
    ).fetchone()
    assert tuple(linha)[:3] == ("ollama:falso", "cls_v1", 0.9)
    assert json.loads(linha[3])["legal_category_1"] == "publico"
    evento = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'CLASSIFICACAO'"
        ).fetchone()[0]
    )
    assert evento["aceita"] is True
    assert "Enunciado:\n" + TEXTO in provedor.chamadas[0]


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        ({"legal_category_1": "misto"}, "legal_category_1 fora"),
        ({"legal_category_2": ["inventado"]}, "legal_category_2 fora"),
        ({"legal_category_2": []}, "legal_category_2 inválida"),
        ({"trecho": "frase que não está no texto"}, "trecho não está"),
        ({"confianca": 1.5}, "confianca fora"),
    ],
)
def test_resposta_invalida_e_rejeitada(
    banco: tuple[sqlite3.Connection, Path, str], campos: dict[str, object], motivo: str
) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    provedor = ProvedorFalso([_resposta(**campos)])
    assert classificacao.classificar(conexao, provedor, alvo, exec_id) is None
    assert conexao.execute("SELECT COUNT(*) FROM classificacao").fetchone()[0] == 0
    evento = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'CLASSIFICACAO'"
        ).fetchone()[0]
    )
    assert evento["aceita"] is False and motivo in evento["motivo"]


def test_amostra_reprodutivel(banco: tuple[sqlite3.Connection, Path, str]) -> None:
    conexao, pasta, _ = banco
    todos = classificacao.alvos(conexao, pasta)
    assert classificacao.amostra(todos, 50) == classificacao.amostra(list(reversed(todos)), 50)


def _executor(codigos: list[int | str]) -> Callable[..., object]:
    def executar(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        codigo = codigos.pop(0)
        saida = "não é json" if codigo == "ruim" else json.dumps({"codigo_de_saida": codigo})
        return subprocess.CompletedProcess([], 0, stdout=saida, stderr="")

    return executar


def test_porteiro_regras() -> None:
    dormidas: list[float] = []
    assert porteiro.decidir("m", 11435, _executor([0]), dormidas.append).rodar
    assert not porteiro.decidir("m", 11435, _executor([2]), dormidas.append).rodar
    terceira = porteiro.decidir("m", 11435, _executor(["ruim"]), dormidas.append)
    assert terceira.rodar and terceira.aviso is not None
    cheia = porteiro.decidir("m", 11435, _executor([1] * 16), dormidas.append)
    assert cheia.rodar and cheia.aviso == "rodou com memória cheia segundo o porteiro"
    assert sum(dormidas) == 15 * 60
