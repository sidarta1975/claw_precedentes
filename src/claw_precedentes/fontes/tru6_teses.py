"""Fonte: teses da TRU da 6ª Região pela página "Teses, Súmulas e Representativos" do TRF6.

A seção "TESES" vai de "São teses fixadas pela Turma Regional…" até "REPRESENTATIVOS DE
CONTROVÉRSIA". Cada tese começa na linha "TESE <n>" (ou "Tese <n>"), no mesmo parágrafo do
texto (separada por ``<br>``) ou em parágrafo próprio, e termina na linha do link "Inteiro
teor".

Regra de texto (``html_v1`` + pontas), igual em todas: parágrafos e linhas entre o título e
"Inteiro teor", juntados com ``\\n``. A referência "(Processo …)" que o tribunal põe no fim do
texto fica no texto, como publicada. Parágrafo que começa por "Suspensa" logo depois do título
é marca de situação: sai do texto e vira a situação.
Identificador: o número da tese.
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

SEM_MARCA = "Sem marca de situação na página de teses da TRU6"
INICIO = "São teses fixadas pela Turma Regional de Uniformização"
FIM = "REPRESENTATIVOS DE CONTROVÉRSIA"
_PARAGRAFO = re.compile(r"(?is)<p\b[^>]*>(.*?)</p>")
_TITULO = re.compile(r"^TESE\s+(\d+)$", re.I)
_INTEIRO_TEOR = re.compile(r"^-?\s*Inteiro teor$")
_SUSPENSA = re.compile(r"^Suspensa\b")
_PROCESSO = re.compile(r"\(\s*Processo:?\s*([\d.\-\s]+?)\s*\)")


def ler_pagina(fonte: str) -> list[TeseLida]:
    """Teses na ordem da página."""
    inicio = fonte.find(INICIO)
    fim = fonte.find(FIM, inicio)
    if inicio < 0 or fim < 0:
        raise FonteInvalida("seção de teses não encontrada")
    teses: list[TeseLida] = []
    atual: dict[str, Any] | None = None

    def fechar() -> None:
        if atual is None:
            return
        texto = aparar_pontas("\n".join(atual["linhas"]))
        if not texto:
            raise FonteInvalida(f"tese {atual['numero']} sem texto")
        processo = _PROCESSO.search(texto)
        teses.append(
            TeseLida(
                len(teses) + 1,
                str(atual["numero"]),
                atual["numero"],
                texto,
                atual["marca"] or SEM_MARCA,
                {
                    "titulo": atual["titulo"],
                    "marca_situacao": atual["marca"],
                    "processo": processo.group(1) if processo else None,
                    "inteiro_teor": atual["inteiro_teor"],
                },
            )
        )

    for bruto in _PARAGRAFO.findall(fonte[inicio:fim]):
        link = re.search(r'href="([^"]+)"', bruto)
        for linha in texto_html_v1(bruto).split("\n"):
            limpa = aparar_pontas(linha)
            titulo = _TITULO.match(limpa)
            if titulo is not None:
                fechar()
                atual = {
                    "numero": int(titulo.group(1)),
                    "titulo": limpa,
                    "linhas": [],
                    "marca": None,
                    "inteiro_teor": None,
                    "aberta": True,
                }
                continue
            if atual is None or not atual["aberta"] or not limpa:
                continue
            if _INTEIRO_TEOR.match(limpa):
                atual["inteiro_teor"] = link.group(1) if link else None
                atual["aberta"] = False
                continue
            if not atual["linhas"] and atual["marca"] is None and _SUSPENSA.match(limpa):
                atual["marca"] = limpa
                continue
            atual["linhas"].append(linha)
    fechar()
    if not teses:
        raise FonteInvalida("seção de teses sem nenhuma 'TESE <n>'")
    return teses


CONFIG = tru_teses.ConfigTeses(
    fonte_id="tru6-teses",
    tribunal="TRU6",
    url=(
        "https://portal.trf6.jus.br/juizados-especiais-federais-inicio/"
        "turma-regional-de-uniformizacao-2/teses-e-representativos/"
    ),
    descricao="TRU6 — teses pela página 'Teses, Súmulas e Representativos' do TRF6",
    metodo_texto=f"{METODO_HTML}+pontas",
    ler=ler_pagina,
    estrutura=frozenset({"html:titulo-TESE", "html:inteiro-teor"}),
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
