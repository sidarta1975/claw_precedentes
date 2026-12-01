"""Fonte: súmulas do TJBA pela página do NUGEPNAC (``/nugep/sumulas/``).

Cada súmula é um bloco ``div.sumula`` com ``div.numero`` ("Súmula <n>"), ``div.status``
(situação literal: "Vigente", "Cancelado"), ``div.enunciado`` (o texto), ``div.meta`` (órgão
e data) e ``div.detalhes`` (referência legislativa e processos paradigmas). Os blocos já vêm
no HTML; o script da página só filtra.

Texto (``html_v1`` + pontas): o conteúdo de ``div.enunciado``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TJBA"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "tjba-sumulas"
URL_PAGINA = "https://www.tjba.jus.br/nugep/sumulas/"
TEXTO_TIPO = "ENUNCIADO"
METODO_TEXTO = f"{METODO_HTML}+pontas"
DESCRICAO = "TJBA — súmulas pela página do NUGEPNAC"

_INICIO = re.compile(r'(?is)<div class="sumula\b[^"]*"[^>]*>')
_CAMPO = {
    "numero": re.compile(r'(?is)<div class="numero">(.*?)</div>'),
    "status": re.compile(r'(?is)<div class="status\b[^"]*">(.*?)</div>'),
    "enunciado": re.compile(r'(?is)<div class="enunciado">(.*?)</div>'),
    "meta": re.compile(r'(?is)<div class="meta">(.*?)</div>'),
    "detalhes": re.compile(r'(?is)<div class="detalhes">(.*?)</div>'),
}
_NUMERO = re.compile(r"^Súmula\s+(\d+)$")


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class SumulaLida:
    """Súmula lida da página."""

    posicao: int
    numero: int
    situacao: str
    texto: str
    meta: str
    detalhes: str
    orgao: str | None


def _limpo(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(fragmento)).strip()


def ler_pagina(fonte: str) -> tuple[list[SumulaLida], list[tuple[int, str, str]]]:
    """Súmulas na ordem da página e blocos rejeitados (posição, motivo, conteúdo)."""
    inicios = [m for m in _INICIO.finditer(fonte)]
    if not inicios:
        raise FonteInvalida("página sem nenhum bloco div.sumula")
    sumulas: list[SumulaLida] = []
    rejeitados: list[tuple[int, str, str]] = []
    for posicao, achado in enumerate(inicios, start=1):
        fim = inicios[posicao].start() if posicao < len(inicios) else len(fonte)
        bloco = fonte[achado.end() : fim]
        partes = {nome: padrao.search(bloco) for nome, padrao in _CAMPO.items()}
        numero = _NUMERO.match(_limpo(partes["numero"].group(1))) if partes["numero"] else None
        texto = (
            aparar_pontas(texto_html_v1(partes["enunciado"].group(1)))
            if partes["enunciado"]
            else ""
        )
        if numero is None or partes["status"] is None or not texto:
            rejeitados.append((posicao, "bloco sem número, situação ou enunciado", _limpo(bloco)))
            continue
        orgao = re.search(r'data-orgao="([^"]*)"', achado.group(0))
        sumulas.append(
            SumulaLida(
                posicao,
                int(numero.group(1)),
                _limpo(partes["status"].group(1)),
                texto,
                _limpo(partes["meta"].group(1)) if partes["meta"] else "",
                aparar_pontas(texto_html_v1(partes["detalhes"].group(1)))
                if partes["detalhes"]
                else "",
                orgao.group(1) if orgao else None,
            )
        )
    return sumulas, rejeitados


def _obter(cliente: ClienteHttp) -> httpx.Response:
    resposta = cliente.obter(URL_PAGINA)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PAGINA}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tjba_sumulas",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "HTML",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def _impressao(*partes: str) -> str:
    return "sha256:" + hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas da página (um único pedido)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente)
        captura = guardar(conexao, pasta_dados, FONTE_ID, URL_PAGINA, resposta, exec_id)
        conexao.commit()
        sumulas, rejeitados = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"html:div.sumula", "html:div.enunciado", "html:div.status"},
            len(sumulas) + len(rejeitados),
            captura.id,
        )
        for posicao, motivo, conteudo in rejeitados:
            contagens["itens_com_erro"] += 1
            if registro.registrar_rejeicao(
                conexao,
                "QUEBRA_COLETA",
                {"motivo": motivo, "conteudo": conteudo},
                exec_id,
                fonte_id=FONTE_ID,
                posicao=posicao,
                impressao_item=_impressao(conteudo),
                captura_id=captura.id,
            ):
                contagens["eventos_erro_novos"] += 1
        for sumula in sumulas:
            if sumula.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"súmula repetida: {sumula.numero}", "texto": sumula.texto},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=sumula.posicao,
                    impressao_item=_impressao(str(sumula.numero), sumula.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(sumula.numero)
            situacoes[sumula.situacao] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(sumula.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(sumula.numero), FONTE_ID
            )
            campos = {
                "orgao": sumula.orgao,
                "meta": sumula.meta,
                "detalhes": sumula.detalhes,
                "posicao_na_pagina": sumula.posicao,
                "url_pagina": URL_PAGINA,
                "metodo_texto": METODO_TEXTO,
            }
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                sumula.texto,
                TEXTO_TIPO,
                campos,
                captura.id,
                exec_id,
                situacao=sumula.situacao,
            )
            contagens["sumulas_lidas"] += 1
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            vistos,
            "não aparece na página de súmulas do NUGEPNAC do TJBA",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_PAGINA,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a página e mostra totais e três súmulas, sem gravar no banco."""
    sumulas, rejeitados = ler_pagina(_obter(cliente).text)
    numeros = {s.numero for s in sumulas}
    maior = max(numeros) if numeros else 0
    return {
        "url": URL_PAGINA,
        "sumulas": len(sumulas),
        "maior_numero": maior or None,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "rejeitados": [(p, m) for p, m, _ in rejeitados],
        "situacoes": dict(Counter(s.situacao for s in sumulas)),
        "exemplos": [{"numero": s.numero, "texto": s.texto[:300]} for s in sumulas[:3]],
    }
