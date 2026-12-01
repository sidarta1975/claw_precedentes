"""Fonte: questões de ordem da TNU pela lista oficial (CJF, ``questoesdeordem.php``).

Identificador ``TNU:ENUNCIADO:QO:<n>`` (``ENUNCIADO`` numerado por órgão, contrato 1.1).
A lista tem o mesmo modelo da lista de súmulas (número, publicação e enunciado); usa-se só
a lista, um pedido por coleta.

Regra própria (``tnu_qo_v1``, opção c aprovada pelo dono em 2026-12-01): o enunciado
(``html_v1`` + pontas) vai até o primeiro marcador de nota, e a nota vai para
``nota_julgamento``. Marcadores: "(Aprovada", "(A Turma Nacional", "(CANCELAMENTO",
"(REVOGAÇÃO", "(ALTERAÇÃO", "(Precedentes:", "(*)", "@@Deliberação" e, logo depois de ponto
ou de ")" e espaço, "Aprovada" ou "REVOGADA". A situação vem da linha de publicação que
começa por CANCELADA, ALTERADA ou REVOGADA (a última), como nas súmulas.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas
from claw_precedentes.fontes.tnu_sumulas import ItemLista, ler_lista, marcas_de_situacao
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TNU"
ESPECIE = "ENUNCIADO"
ORGAO = "QO"
MODULO = "coleta"
FONTE_ID = "tnu-questoes-ordem"
URL_LISTA = "https://www2.cjf.jus.br/phpdoc/virtus/questoesdeordem.php"
SITUACAO_SEM_MARCA = "Sem marca de situação na lista da TNU"
METODO_TEXTO = f"{METODO_HTML}+tnu_qo_v1"
DESCRICAO = "TNU — questões de ordem pela lista oficial (CJF)"

_ROTULO = re.compile(r"QUESTÃO DE ORDEM\s+N[º°o]?\s*(\d+)", re.I)
_NOTA = re.compile(
    r"\((?:Aprovada|A Turma Nacional|CANCELAMENTO|REVOGAÇÃO|ALTERAÇÃO|Precedentes:|\*\))"
    r"|@@Deliberação"
    r"|(?<=[.)])[ \t\xa0]+(?:Aprovada|REVOGADA)\b"
)


def separar_nota(enunciado: str) -> tuple[str, str | None]:
    """(enunciado, nota) pelo primeiro marcador de nota da regra ``tnu_qo_v1``."""
    achado = _NOTA.search(enunciado)
    if achado is None:
        return enunciado, None
    return aparar_pontas(enunciado[: achado.start()]), aparar_pontas(enunciado[achado.start() :])


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"lista": URL_LISTA})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tnu_questoes_ordem",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "HTML",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _obter(cliente: ClienteHttp) -> httpx.Response:
    resposta = cliente.obter(URL_LISTA)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_LISTA}: HTTP {resposta.status_code}")
    return resposta


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def ler(html: str) -> list[ItemLista]:
    """Questões de ordem da lista, na ordem da página."""
    return ler_lista(html, _ROTULO)


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as questões de ordem da lista (um único pedido)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente)
        captura = guardar(conexao, pasta_dados, FONTE_ID, URL_LISTA, resposta, exec_id)
        conexao.commit()
        lidos = ler(resposta.text)
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"lista:QO"},
            len(lidos),
            captura.id,
        )
        for item in lidos:
            if item.numero in vistos:
                contagens["itens_com_erro"] += 1
                continue
            vistos.add(item.numero)
            marcas = marcas_de_situacao(item.publicacao)
            situacao = marcas[-1] if marcas else SITUACAO_SEM_MARCA
            situacoes[situacao] += 1
            texto, nota = separar_nota(item.enunciado)
            external_id = formar(TRIBUNAL, ESPECIE, str(item.numero), orgao=ORGAO)
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, ORGAO, str(item.numero), FONTE_ID
            )
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                texto,
                "ENUNCIADO",
                {
                    "publicacao": list(item.publicacao),
                    "nota_julgamento": nota,
                    "bloco": item.enunciado,
                    "url_lista": URL_LISTA,
                    "metodo_texto": METODO_TEXTO,
                },
                captura.id,
                exec_id,
                situacao=situacao,
            )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            vistos,
            "não aparece na lista de questões de ordem da TNU",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
            orgao=ORGAO,
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["itens_lidos"] = len(vistos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_LISTA,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a lista e mostra totais e três itens, sem gravar no banco."""
    itens = ler(_obter(cliente).text)
    return {
        "url": URL_LISTA,
        "itens": len(itens),
        "exemplos": [
            {"numero": i.numero, "texto": separar_nota(i.enunciado)[0]} for i in itens[:3]
        ],
    }
