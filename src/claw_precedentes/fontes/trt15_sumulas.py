"""Fonte: súmulas do TRT15 pelo PDF oficial "versão compilada" ligado na página de súmulas.

A página ``trt15.jus.br/jurisprudencia/sumulas`` liga PDFs
``versao-compilada_SUMULAS_<dd-mm-aaaa>``; usa-se o de data mais recente no nome.

Regra de texto (``pdf_pypdf_v1``):

- a primeira linha de cada página é o número da página e sai (cabeçalho); página cuja
  primeira linha não é o seu número faz a coleta parar;
- as páginas são juntadas com ``\\n``; cada súmula começa numa linha ``<n> – `` (ou ``-``),
  lida em sequência: só vale como rótulo o número seguinte ao último lido; um rótulo provável
  ("<n> – CANCELADA" ou "<n> – " e maiúsculas) logo além do último lido faz a coleta parar;
- corpo "CANCELADA": sem texto, situação "CANCELADA";
- nos demais, o último parêntese do fim (ato e publicação) vai para ``publicacao``; o resto,
  com corte só das pontas, é o enunciado como publicado (título em maiúsculas incluído).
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
from claw_precedentes.extracao_html import aparar_pontas
from claw_precedentes.extracao_pdf import textos_das_paginas, versao_pypdf
from claw_precedentes.fontes.trt4_orientacoes import ultimo_parentese
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TRT15"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "trt15-sumulas"
URL_PAGINA = "https://trt15.jus.br/jurisprudencia/sumulas"
SITUACAO_SEM_MARCA = "Sem marca de situação no PDF de súmulas do TRT15"
SITUACAO_CANCELADA = "CANCELADA"
METODO_TEXTO = "pdf_pypdf_v1"
TEXTO_TIPO = "ENUNCIADO"
DESCRICAO = "TRT15 — súmulas pelo PDF oficial (versão compilada)"

_LINK = re.compile(
    r'href="([^"]*versao-compilada_SUMULAS_(\d{2})-(\d{2})-(\d{4})[^"]*\.pdf)"', re.I
)
_ROTULO = re.compile(r"(?m)^(\d+)[ \t]*[–-][ \t]*")
_ROTULO_PROVAVEL = re.compile(r"(?m)^(\d+)[ \t]*[–-][ \t]*(?:CANCELADA|[A-ZÀ-Ý“\"]{3})")


class FonteInvalida(RuntimeError):
    """A página ou o PDF não têm a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class SumulaTrt15:
    """Súmula lida do PDF."""

    numero: int
    texto: str
    situacao: str
    publicacao: str | None


def link_do_pdf(html: str) -> str:
    """Endereço do PDF "versão compilada" de data mais recente no nome."""
    achados: list[tuple[tuple[int, int, int], str]] = [
        ((int(a), int(m), int(d)), str(h))
        for h, d, m, a in (
            (x.group(1), x.group(2), x.group(3), x.group(4)) for x in _LINK.finditer(html)
        )
    ]
    if not achados:
        raise FonteInvalida("página sem link versao-compilada_SUMULAS")
    return urljoin(URL_PAGINA, max(achados)[1])


def ler_pdf(paginas: list[str]) -> list[SumulaTrt15]:
    """Súmulas do PDF, na ordem dos números."""
    linhas: list[str] = []
    for indice, pagina in enumerate(paginas, start=1):
        primeira, _, resto = pagina.partition("\n")
        if primeira.strip() != str(indice):
            raise FonteInvalida(f"página {indice} não começa pelo número da página")
        linhas.append(resto)
    texto = "\n".join(linhas)
    rotulos: list[re.Match[str]] = []
    for achado in _ROTULO.finditer(texto):
        if int(achado.group(1)) == len(rotulos) + 1:
            rotulos.append(achado)
    if not rotulos:
        raise FonteInvalida("PDF sem rótulo '1 – '")
    lidos = len(rotulos)
    fora = sorted(
        {
            int(m.group(1))
            for m in _ROTULO_PROVAVEL.finditer(texto)
            if lidos < int(m.group(1)) <= lidos + 3
        }
    )
    if fora:
        raise FonteInvalida(f"rótulo de súmula fora da sequência (falta {lidos + 1}?): {fora}")
    sumulas: list[SumulaTrt15] = []
    for posicao, rotulo in enumerate(rotulos):
        fim = rotulos[posicao + 1].start() if posicao + 1 < len(rotulos) else len(texto)
        corpo = aparar_pontas(texto[rotulo.end() : fim])
        numero = int(rotulo.group(1))
        if corpo == SITUACAO_CANCELADA:
            sumulas.append(SumulaTrt15(numero, "", SITUACAO_CANCELADA, None))
            continue
        final = ultimo_parentese(corpo)
        if final == corpo or not corpo.endswith(final):
            raise FonteInvalida(f"súmula {numero} sem parêntese de ato no fim")
        sumulas.append(
            SumulaTrt15(numero, aparar_pontas(corpo[: -len(final)]), SITUACAO_SEM_MARCA, final)
        )
    return sumulas


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA, "pdf": "versao-compilada_SUMULAS mais recente"})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.trt15_sumulas",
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
    """Coleta todas as súmulas do PDF (página de súmulas + PDF)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    try:
        pagina = _obter(cliente, URL_PAGINA)
        guardar(conexao, pasta_dados, FONTE_ID, URL_PAGINA, pagina, exec_id)
        url_pdf = link_do_pdf(pagina.text)
        documento = _obter(cliente, url_pdf)
        captura = guardar(conexao, pasta_dados, FONTE_ID, url_pdf, documento, exec_id)
        conexao.commit()
        sumulas = ler_pdf(textos_das_paginas(captura.conteudo))
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"pdf:rotulo-sequencial"},
            len(sumulas),
            captura.id,
        )
        for sumula in sumulas:
            situacoes[sumula.situacao] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(sumula.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(sumula.numero), FONTE_ID
            )
            if sumula.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    sumula.texto,
                    TEXTO_TIPO,
                    {
                        "publicacao": sumula.publicacao,
                        "url_pdf": url_pdf,
                        "url_pagina": URL_PAGINA,
                        "metodo_texto": METODO_TEXTO,
                        "versao_pypdf": versao_pypdf(),
                    },
                    captura.id,
                    exec_id,
                    situacao=sumula.situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=sumula.situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        contagens["sumulas_lidas"] = len(sumulas)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": url_pdf,
        "maior_numero": len(sumulas),
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": [],
        "impressao_pdf": "sha256:" + hashlib.sha256(captura.conteudo).hexdigest(),
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a página e o PDF e mostra totais e três súmulas, sem gravar no banco."""
    url_pdf = link_do_pdf(_obter(cliente, URL_PAGINA).text)
    sumulas = ler_pdf(textos_das_paginas(_obter(cliente, url_pdf).content))
    return {
        "url": url_pdf,
        "sumulas": len(sumulas),
        "situacoes": dict(Counter(s.situacao for s in sumulas)),
        "exemplos": [{"numero": s.numero, "texto": s.texto} for s in sumulas[:3]],
    }
