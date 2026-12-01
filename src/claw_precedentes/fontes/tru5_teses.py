"""Fonte: teses fixadas pela TRU da 5ª Região (``jef.trf5.jus.br/turmaRegionalDeUniformizacao``).

A página lista as teses por sessão: um ``<h2>`` "<n>ª Sessão (<data>)" e, para cada tese, um
parágrafo com os rótulos em negrito "Processo:", "Origem:", "Tese fixada:" e "Relator:",
separados por ``<br>``.

Texto (``html_v1`` + pontas): o valor de "Tese fixada:", como publicado (aspas incluídas).
Identificador: a TRU5 não numera as teses; o ``NUMERO`` é o número do (primeiro) processo só
com dígitos, pela regra decidida pelo dono para o TRF6 (2026-12-01, opção a). Sem saltos. O
campo "Processo:" às vezes traz sufixo ("(PJE 2X)") ou vários processos; o literal inteiro
fica em ``processo``. Parágrafo com "Tese fixada:" vazio ou sem processo é rejeitado.
Situação: a página não marca situação; vale a frase fixa de "sem marca".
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

SEM_MARCA = "Sem marca de situação na página de teses da TRU5"
_BLOCO = re.compile(r"(?is)<(h2|p)\b[^>]*>(.*?)</\1>")
_ROTULO = re.compile(r"^\s*(Processo|Origem|Tese fixada|Relator|Relatora):\s*(.*)$", re.S)
_PROCESSO = re.compile(r"\d{7}-\d{2}\.\d{4}\.4\.05\.\d{4}")
REGRA_ID = "número do (primeiro) processo só com dígitos (regra do dono, 2026-12-01)"


def ler_pagina(fonte: str) -> list[TeseLida]:
    """Teses na ordem da página."""
    inicio = fonte.find("Teses Fixadas</a></h1>")
    if inicio < 0:
        raise FonteInvalida("página sem o título 'Teses Fixadas'")
    teses: list[TeseLida] = []
    sessao: str | None = None
    for tag, bruto in _BLOCO.findall(fonte[inicio:]):
        texto = texto_html_v1(bruto)
        if tag.lower() == "h2":
            sessao = aparar_pontas(texto)
            continue
        campos: dict[str, str] = {}
        for linha in texto.split("\n"):
            achado = _ROTULO.match(linha)
            if achado is not None:
                campos[achado.group(1)] = aparar_pontas(achado.group(2))
        if "Tese fixada" not in campos:
            continue
        processo = campos.get("Processo", "")
        primeiro = _PROCESSO.search(processo)
        erro = None
        if primeiro is None or not campos["Tese fixada"]:
            erro = f"tese sem processo ou sem texto: {aparar_pontas(texto)!r}"
        teses.append(
            TeseLida(
                len(teses) + 1,
                re.sub(r"\D", "", primeiro.group(0)) if primeiro else "",
                None,
                campos["Tese fixada"] or aparar_pontas(texto),
                SEM_MARCA,
                {
                    "sessao": sessao,
                    "processo": processo,
                    "origem": campos.get("Origem"),
                    "relator": campos.get("Relator", campos.get("Relatora")),
                    "identificador": REGRA_ID,
                },
                erro,
            )
        )
    if not teses:
        raise FonteInvalida("página sem nenhuma 'Tese fixada:'")
    return teses


CONFIG = tru_teses.ConfigTeses(
    fonte_id="tru5-teses",
    tribunal="TRU5",
    url="https://jef.trf5.jus.br/turmaRegionalDeUniformizacao/teses.php",
    descricao="TRU5 — teses fixadas pela página da Turma Regional de Uniformização (JEF/TRF5)",
    metodo_texto=f"{METODO_HTML}+pontas",
    ler=ler_pagina,
    estrutura=frozenset({"rotulo:Processo", "rotulo:Origem", "rotulo:Tese fixada"}),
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
