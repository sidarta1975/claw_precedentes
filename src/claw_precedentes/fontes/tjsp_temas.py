"""Leitura comum dos temas de IRDR e IAC do TJSP (NUGEPNAC, ``/NugepNac/<tipo>``).

A lista dá, para cada incidente admitido, o título ``Tema <n> – <tipo> – … (<SITUAÇÃO>)`` e o
link da página de detalhe (``DetalheTema?codigoNoticia=…``). A página de detalhe traz, em
``div.noticia-content``, campos rotulados: um ``<strong>`` no começo do parágrafo (ou da
linha, após ``<br>``) terminado por ":" abre o campo; parágrafos sem rótulo continuam o
campo anterior. O valor de cada campo é o ``html_v1`` do trecho entre um rótulo e o
seguinte, com corte só das pontas.

Texto: o primeiro campo cujo rótulo começa por "Tese firmada" ou "Teses firmadas" (sem
diferença de maiúsculas), como ``TESE``; sem ele, o campo "Questão submetida a julgamento",
como ``QUESTAO``. Rótulos de tese que citam outro tribunal ou tema de outro tribunal (STJ,
STF, TST, por sigla ou por extenso, "Repetitivo", "Repercussão") não contam; esses e os
demais campos vão para ``campos_fonte_json``.

Situação: o último parêntese do título escrito só em maiúsculas (ou o trecho final
"- TEMA CANCELADO"); sem ele, ``SITUACAO_ADMITIDO``, porque a lista é a de incidentes
admitidos.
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
from html.parser import HTMLParser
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

TRIBUNAL = "TJSP"
MODULO = "coleta"
URL_BASE = "https://www.tjsp.jus.br/NugepNac/"
SITUACAO_ADMITIDO = "Admitido (lista de incidentes admitidos do TJSP)"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"

_MARCA_ROTULO = "\x01"
_MARCA_BLOCO = "\x03"
_ROTULO = re.compile(_MARCA_ROTULO + r"+([^\n\x01]{1,150}?)[ \t\xa0]*:")
_SITUACAO_PARENTESE = re.compile(r"\(([A-ZÀ-Ý0-9][A-ZÀ-Ý0-9 ]*)\)")
_SITUACAO_FINAL = re.compile(r"\s[-–]\s+([A-ZÀ-Ý][A-ZÀ-Ý ]+)\s*\Z")
_TITULO = re.compile(r"Tema\s+0*(\d+)\b")
_OUTROS_TRIBUNAIS = re.compile(
    r"\b(STJ|STF|TST)\b|Repetitivo|Repercuss|Superior Tribunal|Supremo Tribunal|Tribunal Superior",
    re.I,
)
_ROTULO_TESE = re.compile(r"teses?\s+firmadas?\b", re.I)
_ROTULO_QUESTAO = re.compile(r"questão\s+submetida\b", re.I)


class FonteInvalida(RuntimeError):
    """A lista ou as páginas não têm a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    caminho: str
    descricao: str

    @property
    def url_lista(self) -> str:
        """Endereço da lista de temas."""
        return URL_BASE + self.caminho


@dataclass(frozen=True)
class ItemLista:
    """Tema da lista: número, título literal e endereço da página de detalhe."""

    numero: int
    titulo: str
    url: str


@dataclass(frozen=True)
class Detalhe:
    """Página de detalhe lida: título e campos rotulados, na ordem da página."""

    titulo: str
    campos: tuple[tuple[str, str], ...]

    def campo(self, padrao: re.Pattern[str]) -> tuple[str, str] | None:
        """Primeiro campo cujo rótulo começa por ``padrao`` e não cita outro tribunal."""
        for rotulo, valor in self.campos:
            if padrao.match(rotulo) and not _OUTROS_TRIBUNAIS.search(rotulo):
                return rotulo, valor
        return None

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, tese) se houver tese firmada; senão (``QUESTAO``, questão)."""
        tese = self.campo(_ROTULO_TESE)
        if tese is not None and tese[1]:
            return "TESE", tese[1]
        questao = self.campo(_ROTULO_QUESTAO)
        return "QUESTAO", questao[1] if questao is not None else ""


class _Lista(HTMLParser):
    def __init__(self, caminho: str) -> None:
        super().__init__(convert_charrefs=True)
        self._caminho = caminho
        self.itens: list[tuple[str, str]] = []
        self._href: str | None = None
        self._partes: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href") or ""
        if tag == "a" and f"/NugepNac/{self._caminho}/DetalheTema" in href:
            self._href, self._partes = href, []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.itens.append((self._href, "".join(self._partes)))
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._partes.append(data)


def _espacos(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def ler_lista(html: str, config: ConfigTemas) -> list[ItemLista]:
    """Temas da lista, na ordem da página (links repetidos contam uma vez)."""
    leitor = _Lista(config.caminho)
    leitor.feed(html)
    leitor.close()
    itens: list[ItemLista] = []
    vistos: set[str] = set()
    for href, texto in leitor.itens:
        titulo = _espacos(texto)
        if not titulo:
            continue
        url = urljoin(config.url_lista, href)
        if url in vistos:
            continue
        vistos.add(url)
        achado = _TITULO.match(titulo)
        if achado is None:
            raise FonteInvalida(f"item da lista fora do padrão: {titulo[:80]!r}")
        itens.append(ItemLista(int(achado.group(1)), titulo, url))
    if not itens:
        raise FonteInvalida("lista sem nenhum tema")
    return itens


def situacao_do_titulo(titulo: str) -> str:
    """Último parêntese em maiúsculas (ou "- TEMA CANCELADO" no fim); senão, admitido."""
    candidatos = [(m.start(), m.group(1).strip()) for m in _SITUACAO_PARENTESE.finditer(titulo)]
    final = _SITUACAO_FINAL.search(titulo)
    if final is not None:
        candidatos.append((final.start(), final.group(1).strip()))
    if not candidatos:
        return SITUACAO_ADMITIDO
    return max(candidatos)[1]


def campos_rotulados(fragmento: str) -> tuple[tuple[str, str], ...]:
    """Campos ``(rótulo, valor)`` de um trecho de HTML com rótulos em ``<strong>``."""
    marcado = re.sub(r"(?i)<strong\b", _MARCA_ROTULO + "<strong", fragmento)
    marcado = re.sub(r"(?i)<(p|br|div|li)\b", _MARCA_BLOCO + r"<\1", marcado)
    campos: list[tuple[str, list[str]]] = []
    for bloco in texto_html_v1(marcado).split(_MARCA_BLOCO):
        inicio = bloco.lstrip(" \t\r\n\xa0")
        achado = _ROTULO.match(inicio) if inicio.startswith(_MARCA_ROTULO) else None
        if achado is not None:
            rotulo = _espacos(achado.group(1).replace("\xa0", " "))
            campos.append((rotulo, [inicio[achado.end() :]]))
        elif campos:
            campos[-1][1].append(bloco)
    return tuple(
        (rotulo, aparar_pontas("".join(partes).replace(_MARCA_ROTULO, "")))
        for rotulo, partes in campos
    )


def ler_detalhe(html: str, item: ItemLista) -> Detalhe:
    """Lê a página de detalhe; ``ValueError`` se faltar o conteúdo ou o número não conferir."""
    inicio = html.find('<div class="noticia-content')
    if inicio < 0:
        raise ValueError("página sem div.noticia-content")
    fim = html.find("</article>", inicio)
    cabecalho = re.search(r"(?s)<header>(.*?)</header>", html[html.rfind("<article", 0, inicio) :])
    titulo = _espacos(texto_html_v1(cabecalho.group(1))) if cabecalho else ""
    achado = _TITULO.match(titulo)
    if achado is None or int(achado.group(1)) != item.numero:
        raise ValueError(f"título não confere com o tema {item.numero}: {titulo[:80]!r}")
    corpo = html[html.find(">", inicio) + 1 : fim if fim > 0 else len(html)]
    campos = campos_rotulados(corpo)
    if not campos:
        raise ValueError("página sem campos rotulados")
    return Detalhe(titulo, campos)


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTemas) -> None:
    enderecos = json.dumps({"lista": config.url_lista, "detalhe": "DetalheTema da lista"})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tjsp_temas",
            config.fonte_id,
            TRIBUNAL,
            config.descricao,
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


def _campos(item: ItemLista, detalhe: Detalhe, situacao: str) -> dict[str, Any]:
    return {
        "titulo_lista": item.titulo,
        "titulo_pagina": detalhe.titulo,
        "situacao_titulo": situacao,
        "campos": [{"rotulo": r, "valor": v} for r, v in detalhe.campos],
        "url_lista": item.url,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigTemas,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta a lista e a página de detalhe de cada tema."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    try:
        resposta = _obter(cliente, config.url_lista)
        captura_lista = guardar(
            conexao, pasta_dados, config.fonte_id, config.url_lista, resposta, exec_id
        )
        conexao.commit()
        itens = ler_lista(resposta.text, config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {"lista:DetalheTema"},
            len(itens),
            captura_lista.id,
        )
        unicos: dict[int, ItemLista] = {}
        for item in itens:
            if item.numero in unicos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"tema repetido na lista: {item.numero}", "titulo": item.titulo},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=item.numero,
                    impressao_item=_impressao(item.titulo, item.url),
                    captura_id=captura_lista.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            unicos[item.numero] = item
        for numero, item in sorted(unicos.items()):
            pagina = _obter(cliente, item.url)
            captura = guardar(conexao, pasta_dados, config.fonte_id, item.url, pagina, exec_id)
            conexao.commit()
            try:
                detalhe = ler_detalhe(pagina.text, item)
            except ValueError as erro:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": str(erro), "url": item.url, "titulo": item.titulo},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=numero,
                    impressao_item=_impressao(pagina.text),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            situacao = situacao_do_titulo(item.titulo)
            tipo, texto = detalhe.tipo_e_texto
            situacoes[situacao] += 1
            contagens["temas_lidos"] += 1
            external_id = formar(TRIBUNAL, config.especie, str(numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, str(numero), config.fonte_id
            )
            if texto:
                tipos[tipo] += 1
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    texto,
                    tipo,
                    _campos(item, detalhe, situacao),
                    captura.id,
                    exec_id,
                    situacao=situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            config.especie,
            set(unicos),
            f"não aparece na lista de {config.especie} do TJSP",
            (hoje or date.today()).isoformat(),
            f"fontes.{config.fonte_id}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["itens_na_lista"] = len(itens)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(
            conexao, exec_id, MODULO, config.fonte_id, dict(contagens), _descrever_erro(erro)
        )
        raise
    execucao.concluir(conexao, exec_id, MODULO, config.fonte_id, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": config.url_lista,
        "maior_numero": max(unicos) if unicos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTemas) -> dict[str, Any]:
    """Lê a lista e as páginas dos três primeiros temas, sem gravar no banco."""
    itens = ler_lista(_obter(cliente, config.url_lista).text, config)
    numeros = {i.numero for i in itens}
    maior = max(numeros)
    exemplos = []
    for item in itens[:3]:
        detalhe = ler_detalhe(_obter(cliente, item.url).text, item)
        tipo, texto = detalhe.tipo_e_texto
        exemplos.append(
            {
                "numero": item.numero,
                "situacao": situacao_do_titulo(item.titulo),
                "tipo": tipo,
                "texto": texto,
                "rotulos": [r for r, _ in detalhe.campos],
            }
        )
    return {
        "url": config.url_lista,
        "itens": len(itens),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "situacoes": dict(Counter(situacao_do_titulo(i.titulo) for i in itens)),
        "exemplos": exemplos,
    }
