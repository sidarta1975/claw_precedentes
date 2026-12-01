"""Fonte: súmulas do TRF4 pela página oficial (``controlador.php?acao=sumulas_trf4``).

Cada súmula começa em ``<strong>SÚMULA <n></strong>``. Até "Precedentes:", o trecho é
dividido nos ``<br>``: o primeiro segmento não vazio é o verbete (``html_v1`` + pontas); os
demais são as linhas de publicação. Uma linha de publicação que termina em ``(*) <marca>``
dá a situação literal (a última, se houver mais de uma); sem marca, ``SITUACAO_SEM_MARCA``.
Os links de precedentes vão para ``campos_fonte_json``.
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
from urllib.parse import urljoin

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TRF4"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "trf4-sumulas"
URL_PAGINA = "https://www.trf4.jus.br/trf4/controlador.php?acao=sumulas_trf4"
SITUACAO_SEM_MARCA = "Sem marca de situação na página do TRF4"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
TEXTO_TIPO = "ENUNCIADO"
DESCRICAO = "TRF4 — súmulas pela página oficial (acao=sumulas_trf4)"

_ROTULO = re.compile(r"<strong>\s*SÚMULA\s+(\d+)\s*</strong>", re.I)
_BR = re.compile(r"<br\s*/?>", re.I)
_MARCA = re.compile(r"\(\*\)\s*([^()]+?)\s*\Z")
_LINK = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.I | re.S)


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class SumulaTrf4:
    """Súmula lida: verbete, linhas de publicação, situação e precedentes."""

    posicao: int
    numero: int
    texto: str
    publicacao: tuple[str, ...]
    situacao: str
    precedentes: tuple[tuple[str, str], ...]


def _texto(fragmento: str) -> str:
    return aparar_pontas(texto_html_v1(fragmento))


def ler_pagina(html: str) -> list[SumulaTrf4]:
    """Súmulas na ordem da página."""
    inicio = html.find('id="divConteudo"')
    if inicio < 0:
        raise FonteInvalida("página sem divConteudo")
    corpo = html[inicio:]
    rotulos = list(_ROTULO.finditer(corpo))
    if not rotulos:
        raise FonteInvalida("página sem nenhum <strong>SÚMULA <n></strong>")
    sumulas: list[SumulaTrf4] = []
    for posicao, rotulo in enumerate(rotulos, start=1):
        fim = rotulos[posicao].start() if posicao < len(rotulos) else len(corpo)
        bloco = corpo[rotulo.end() : fim]
        corte = bloco.find("<hr")
        if corte >= 0:
            bloco = bloco[:corte]
        antes, _, depois = bloco.partition("Precedentes:")
        segmentos = [s for s in (_texto(p) for p in _BR.split(antes)) if s]
        if not segmentos:
            raise FonteInvalida(f"súmula {rotulo.group(1)} sem verbete")
        publicacao = tuple(segmentos[1:])
        marcas = [m.group(1) for m in (_MARCA.search(p) for p in publicacao) if m]
        precedentes = tuple((_texto(t), urljoin(URL_PAGINA, h)) for h, t in _LINK.findall(depois))
        sumulas.append(
            SumulaTrf4(
                posicao,
                int(rotulo.group(1)),
                segmentos[0],
                publicacao,
                marcas[-1] if marcas else SITUACAO_SEM_MARCA,
                precedentes,
            )
        )
    return sumulas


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
            "fontes.trf4_sumulas",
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
        lidas = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"html:strong-SUMULA"},
            len(lidas),
            captura.id,
        )
        for sumula in lidas:
            if sumula.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"súmula repetida na página: {sumula.numero}"},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=sumula.posicao,
                    impressao_item=_impressao(sumula.texto),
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
                "publicacao": list(sumula.publicacao),
                "precedentes": [{"texto": t, "url": u} for t, u in sumula.precedentes],
                "posicao_na_pagina": sumula.posicao,
                "url_pagina": URL_PAGINA,
                "metodo_texto": METODO_TEXTO,
                "corte_pontas": CORTE_PONTAS,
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
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            vistos,
            "não aparece na página de súmulas do TRF4",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["sumulas_lidas"] = len(vistos)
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
    sumulas = ler_pagina(_obter(cliente).text)
    numeros = {s.numero for s in sumulas}
    maior = max(numeros)
    return {
        "url": URL_PAGINA,
        "sumulas": len(sumulas),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "situacoes": dict(Counter(s.situacao for s in sumulas)),
        "exemplos": [
            {"numero": s.numero, "texto": s.texto, "publicacao": s.publicacao} for s in sumulas[:3]
        ],
    }
