"""Fonte: teses prevalecentes do TRT6 pela página oficial (``/portal/teses-prevalecentes-…``).

O Pangea do TRT4 não tem as teses prevalecentes do TRT6. Cada tese é um parágrafo cujo começo
em negrito é "TESE Nº <n> – <TÍTULO>." e o resto é o texto; o parágrafo seguinte traz a
resolução administrativa e o processo de origem.

Regra própria do site (``trt6_teses_v1``, decisão 2 do dono de 2026-12-01, opção c): o título
é o trecho em ``<strong>`` (vai para ``titulo``); o texto é o resto do parágrafo (``html_v1`` +
pontas); o parágrafo seguinte, se começar por "Resolução", vai para ``publicacao``.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.fontes import tru_teses
from claw_precedentes.fontes.tru_teses import FonteInvalida, TeseLida

SEM_MARCA = "Sem marca de situação na página de teses prevalecentes do TRT6"
_PARAGRAFO = re.compile(r"(?is)<p\b[^>]*>(.*?)</p>")
_TITULO = re.compile(r"(?is)^\s*<strong\b[^>]*>(.*?)</strong>(.*)$")
_NUMERO = re.compile(r"^TESE Nº\s*(\d+)\s*[–-]\s*(.*)$", re.S)


def ler_pagina(fonte: str) -> list[TeseLida]:
    """Teses na ordem da página."""
    paragrafos = _PARAGRAFO.findall(fonte)
    teses: list[TeseLida] = []
    for indice, bruto in enumerate(paragrafos):
        partes = _TITULO.match(bruto)
        if partes is None:
            continue
        titulo = re.sub(r"\s+", " ", texto_html_v1(partes.group(1))).strip()
        numero = _NUMERO.match(titulo)
        if numero is None:
            continue
        texto = aparar_pontas(texto_html_v1(partes.group(2)))
        seguinte = (
            re.sub(r"\s+", " ", texto_html_v1(paragrafos[indice + 1])).strip()
            if indice + 1 < len(paragrafos)
            else ""
        )
        teses.append(
            TeseLida(
                len(teses) + 1,
                numero.group(1),
                int(numero.group(1)),
                texto,
                SEM_MARCA,
                {
                    "titulo": titulo,
                    "publicacao": seguinte if seguinte.startswith("Resolução") else None,
                },
                None if texto else "tese sem texto depois do título",
            )
        )
    if not teses:
        raise FonteInvalida("página sem nenhuma 'TESE Nº <n>'")
    return teses


CONFIG = tru_teses.ConfigTeses(
    fonte_id="trt6-teses",
    tribunal="TRT06",
    url="https://www.trt6.jus.br/portal/teses-prevalecentes-de-uniformizacao-da-jurisprudencia",
    descricao="TRT6 — teses prevalecentes pela página oficial (regra trt6_teses_v1)",
    metodo_texto=f"{METODO_HTML}+trt6_teses_v1",
    ler=ler_pagina,
    estrutura=frozenset({"html:strong-TESE"}),
)
TRIBUNAL = CONFIG.tribunal
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as teses da página."""
    return tru_teses.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Página e três teses, sem gravar no banco."""
    return tru_teses.inspecionar(cliente, CONFIG)
