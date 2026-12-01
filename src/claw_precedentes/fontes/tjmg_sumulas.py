"""Fonte: súmulas do TJMG pelo PDF oficial "Todos os enunciados" ligado na lista de súmulas.

A página ``/portal-tjmg/jurisprudencia/consulta-de-jurisprudencia/lista-de-sumulas.htm`` liga
o PDF com todos os enunciados de súmula. Regra de texto (``pdf_pypdf_v1``):

- a primeira linha de cada página, quando só tem algarismos, é o número impresso da página e
  sai;
- cada enunciado começa numa linha ``ENUNCIADO <n>`` (ou ``ENUNCIADO <n> - <MARCA>``) sem
  pontilhado (as linhas com pontilhado são do sumário) e vai até o próximo enunciado;
- o verbete é o trecho entre o cabeçalho e a linha "Órgão Julgador", com corte só das pontas;
  o resto (órgão, datas, referências, precedentes, notas) vai para ``detalhes``;
- a marca do cabeçalho ("CANCELADO") é a situação literal; sem marca, ``SITUACAO_SEM_MARCA``.
"""

from __future__ import annotations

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
from claw_precedentes.extracao_html import aparar_pontas
from claw_precedentes.extracao_pdf import textos_das_paginas, versao_pypdf
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TJMG"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "tjmg-sumulas"
URL_PAGINA = (
    "https://www.tjmg.jus.br/portal-tjmg/jurisprudencia/consulta-de-jurisprudencia/"
    "lista-de-sumulas.htm"
)
SITUACAO_SEM_MARCA = "Sem marca de situação no PDF de súmulas do TJMG"
METODO_TEXTO = "pdf_pypdf_v1"
TEXTO_TIPO = "ENUNCIADO"
DESCRICAO = "TJMG — súmulas pelo PDF oficial com todos os enunciados"

_LINK = re.compile(r'href="([^"]*Todos[^"]*enunciados[^"]*\.pdf)"', re.I)
_CABECALHO = re.compile(r"(?m)^[ \t]*ENUNCIADO[ \t]+(\d+)[ \t]*(?:-[ \t]*([^.\n]+?))?[ \t]*$")
_FIM_VERBETE = re.compile(r"(?m)^[ \t]*Órgão Julgador[ \t]*$")
_NUMERO_PAGINA = re.compile(r"\A[ \t]*\d+[ \t]*\n")


class FonteInvalida(RuntimeError):
    """A página ou o PDF não têm a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class SumulaTjmg:
    """Enunciado lido do PDF."""

    numero: int
    texto: str
    situacao: str
    detalhes: str


def link_do_pdf(html: str) -> str:
    """Endereço do PDF com todos os enunciados (primeiro link desse tipo na página)."""
    achado = _LINK.search(html)
    if achado is None:
        raise FonteInvalida("página sem link do PDF 'Todos os enunciados'")
    return urljoin(URL_PAGINA, str(achado.group(1)))


def ler_pdf(paginas: list[str]) -> tuple[list[SumulaTjmg], list[tuple[int, str]]]:
    """Enunciados do PDF e cabeçalhos rejeitados (número, motivo)."""
    texto = "\n".join(_NUMERO_PAGINA.sub("", p, count=1) for p in paginas)
    cabecalhos = list(_CABECALHO.finditer(texto))
    if not cabecalhos:
        raise FonteInvalida("PDF sem cabeçalho 'ENUNCIADO <n>'")
    sumulas: list[SumulaTjmg] = []
    rejeitados: list[tuple[int, str]] = []
    for posicao, cabecalho in enumerate(cabecalhos):
        fim = cabecalhos[posicao + 1].start() if posicao + 1 < len(cabecalhos) else len(texto)
        corpo = texto[cabecalho.end() : fim]
        numero = int(cabecalho.group(1))
        corte = _FIM_VERBETE.search(corpo)
        if corte is None:
            rejeitados.append((numero, "enunciado sem a linha 'Órgão Julgador'"))
            continue
        marca = (cabecalho.group(2) or "").strip()
        sumulas.append(
            SumulaTjmg(
                numero,
                aparar_pontas(corpo[: corte.start()]),
                marca or SITUACAO_SEM_MARCA,
                aparar_pontas(corpo[corte.start() :]),
            )
        )
    return sumulas, rejeitados


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA, "pdf": "link 'Todos os enunciados'"})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tjmg_sumulas",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "PDF",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os enunciados do PDF (página da lista + PDF)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        pagina = _obter(cliente, URL_PAGINA)
        guardar(conexao, pasta_dados, FONTE_ID, URL_PAGINA, pagina, exec_id)
        url_pdf = link_do_pdf(pagina.text)
        documento = _obter(cliente, url_pdf)
        captura = guardar(conexao, pasta_dados, FONTE_ID, url_pdf, documento, exec_id)
        conexao.commit()
        sumulas, rejeitados = ler_pdf(textos_das_paginas(captura.conteudo))
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"pdf:enunciado", "fim:Órgão Julgador"},
            len(sumulas) + len(rejeitados),
            captura.id,
        )
        for numero, motivo in rejeitados:
            contagens["itens_com_erro"] += 1
            if registro.registrar_rejeicao(
                conexao,
                "QUEBRA_COLETA",
                {"motivo": motivo},
                exec_id,
                fonte_id=FONTE_ID,
                posicao=numero,
                impressao_item=f"enunciado {numero}: {motivo}",
                captura_id=captura.id,
            ):
                contagens["eventos_erro_novos"] += 1
        for sumula in sumulas:
            if sumula.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"enunciado repetido no PDF: {sumula.numero}"},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=sumula.numero,
                    impressao_item=f"repetido {sumula.numero}: {sumula.texto[:200]}",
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
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                sumula.texto,
                TEXTO_TIPO,
                {
                    "detalhes": sumula.detalhes,
                    "url_pdf": url_pdf,
                    "url_pagina": URL_PAGINA,
                    "metodo_texto": METODO_TEXTO,
                    "versao_pypdf": versao_pypdf(),
                },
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
            "não aparece no PDF de súmulas do TJMG",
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
        "url": url_pdf,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a página e o PDF e mostra totais e três enunciados, sem gravar no banco."""
    url_pdf = link_do_pdf(_obter(cliente, URL_PAGINA).text)
    sumulas, rejeitados = ler_pdf(textos_das_paginas(_obter(cliente, url_pdf).content))
    numeros = {s.numero for s in sumulas}
    maior = max(numeros) if numeros else 0
    return {
        "url": url_pdf,
        "sumulas": len(sumulas),
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "rejeitados": rejeitados,
        "situacoes": dict(Counter(s.situacao for s in sumulas)),
        "exemplos": [{"numero": s.numero, "texto": s.texto} for s in sumulas[:3]],
    }
