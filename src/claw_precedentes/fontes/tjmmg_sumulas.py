"""Fonte: súmulas do TJMMG pela página oficial (``tjmmg.jus.br/sumulas/``).

Regra própria do site (``tjmmg_v1``, decisão 2 do dono de 2026-12-01, opção c):
- lê o conteúdo da página de ``entry-content`` até ``</article>``;
- cada súmula começa no parágrafo "SÚMULA <n>";
- os parágrafos seguintes são lidos por ``html_v1`` e divididos em linhas (``<br>``);
- o verbete são as linhas até a primeira que começa por "Referência legislativa",
  "Precedente" ou "(" (nota de aprovação);
- as linhas a partir daí vão para ``depois_do_texto``.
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

SEM_MARCA = "Sem marca de situação na página de súmulas do TJMMG"
_PARAGRAFO = re.compile(r"(?is)<p\b[^>]*>(.*?)</p>")
_TITULO = re.compile(r"^SÚMULA\s+(\d+)$")
_FIM = re.compile(r"^(Referência legislativa|Precedente|\()")


def ler_pagina(fonte: str) -> list[TeseLida]:
    """Súmulas na ordem da página."""
    inicio = fonte.find("entry-content")
    if inicio < 0:
        raise FonteInvalida("página sem o conteúdo 'entry-content'")
    itens: list[tuple[int, list[str], list[str]]] = []
    fim = fonte.find("</article>", inicio)
    for bruto in _PARAGRAFO.findall(fonte[inicio : fim if fim > 0 else len(fonte)]):
        texto = texto_html_v1(bruto)
        titulo = _TITULO.match(re.sub(r"\s+", " ", texto).strip())
        if titulo is not None:
            itens.append((int(titulo.group(1)), [], []))
            continue
        if not itens:
            continue
        _, verbete, depois = itens[-1]
        for linha in texto.split("\n"):
            limpa = aparar_pontas(linha)
            if not limpa:
                continue
            if depois or _FIM.match(limpa):
                depois.append(limpa)
            else:
                verbete.append(linha)
    if not itens:
        raise FonteInvalida("página sem nenhum 'SÚMULA <n>'")
    return [
        TeseLida(
            posicao,
            str(numero),
            numero,
            aparar_pontas("\n".join(verbete)),
            SEM_MARCA,
            {"depois_do_texto": depois},
            None if verbete else "súmula sem verbete",
        )
        for posicao, (numero, verbete, depois) in enumerate(itens, start=1)
    ]


CONFIG = tru_teses.ConfigTeses(
    fonte_id="tjmmg-sumulas",
    tribunal="TJMMG",
    url="https://tjmmg.jus.br/sumulas/",
    descricao="TJMMG — súmulas pela página oficial (regra tjmmg_v1)",
    metodo_texto=f"{METODO_HTML}+tjmmg_v1",
    ler=ler_pagina,
    estrutura=frozenset({"html:p-SUMULA"}),
    especie="SUMULA",
    texto_tipo="ENUNCIADO",
)
TRIBUNAL = CONFIG.tribunal
FONTE_ID = CONFIG.fonte_id


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas da página."""
    return tru_teses.coletar(conexao, pasta_dados, cliente, CONFIG, hoje)


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Página e três súmulas, sem gravar no banco."""
    return tru_teses.inspecionar(cliente, CONFIG)
