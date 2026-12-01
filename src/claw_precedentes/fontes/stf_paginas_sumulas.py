"""Leitura comum das páginas de súmulas do STF (``sumariosumulas.asp``).

A lista (``base=<n>``) dá número, link e marca de situação (``<em>``). O texto vem da página
de cada súmula: primeiro ``div.parCOM`` depois do ``div.titulo``, por ``html_v1``, com corte
só de espaço, tabulação e quebras nas pontas. Se o fim do texto for idêntico à marca da lista,
ela sai do texto e vai para ``marca_no_texto``. As demais seções vão para ``campos_fonte_json``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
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
from claw_precedentes.extracao_html import aparar_pontas, secoes, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "STF"
MODULO = "coleta"
URL_JURISPRUDENCIA = "https://portal.stf.jus.br/jurisprudencia/"
SITUACAO_SEM_MARCA = "Em vigor (lista oficial do STF)"
METODO_TEXTO = "html_v1+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
TEXTO_TIPO = "ENUNCIADO"


class FonteInvalida(RuntimeError):
    """A lista ou as páginas não têm a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigSumulasStf:
    """O que muda entre súmulas vinculantes e súmulas."""

    fonte_id: str
    especie: str
    base: int
    rotulo: str
    descricao: str
    nome_lista: str

    @property
    def url_lista(self) -> str:
        """Endereço da lista oficial."""
        return f"{URL_JURISPRUDENCIA}sumariosumulas.asp?base={self.base}"


@dataclass(frozen=True)
class ItemLista:
    """Item da lista oficial: número, rótulo literal, marca literal e endereço."""

    numero: int
    rotulo: str
    marca: str | None
    url: str


@dataclass(frozen=True)
class PaginaSumula:
    """Página individual lida: título, enunciado, marca retirada do texto e seções."""

    titulo: str
    enunciado: str
    marca_no_texto: str | None
    secoes: dict[str, str] = field(default_factory=dict)


@dataclass
class _ItemEmLeitura:
    href: str
    partes: list[str] = field(default_factory=list)
    marca: list[str] | None = None
    profundidade: int = 1
    em: int = 0


class _Lista(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.itens: list[tuple[str, str, str | None]] = []
        self._div: int = 0
        self._atual: _ItemEmLeitura | None = None
        self._dentro_item = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        atributos = dict(attrs)
        if tag == "div":
            if self._dentro_item:
                self._dentro_item += 1
            elif "sumula-item" in (atributos.get("class") or "").split():
                self._dentro_item = 1
            return
        if not self._dentro_item:
            return
        if tag == "a" and self._atual is None:
            self._atual = _ItemEmLeitura(atributos.get("href") or "")
        elif tag == "em" and self._atual is not None:
            self._atual.em += 1
            if self._atual.marca is None:
                self._atual.marca = []
        elif tag == "br" and self._atual is not None:
            self._atual.partes.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self._dentro_item:
            self._dentro_item -= 1
        elif tag == "em" and self._atual is not None and self._atual.em:
            self._atual.em -= 1
        elif tag == "a" and self._atual is not None:
            marca = "".join(self._atual.marca).strip() if self._atual.marca is not None else None
            self.itens.append((self._atual.href, "".join(self._atual.partes), marca or None))
            self._atual = None

    def handle_data(self, data: str) -> None:
        if self._atual is not None:
            self._atual.partes.append(data)
            if self._atual.em and self._atual.marca is not None:
                self._atual.marca.append(data)


def ler_lista(html: str, config: ConfigSumulasStf) -> list[ItemLista]:
    """Itens da lista oficial, na ordem da página."""
    leitor = _Lista()
    leitor.feed(html)
    leitor.close()
    padrao = re.compile(rf"{re.escape(config.rotulo)}\s+(\d+)(?:\s.*)?", re.S)
    itens: list[ItemLista] = []
    for href, texto, marca in leitor.itens:
        rotulo = texto.strip()
        achado = padrao.fullmatch(rotulo)
        if achado is None or not href:
            raise FonteInvalida(f"item da lista fora do padrão: {rotulo!r}")
        itens.append(
            ItemLista(int(achado.group(1)), rotulo, marca, urljoin(config.url_lista, href))
        )
    if not itens:
        raise FonteInvalida("lista sem nenhum item sumula-item")
    return itens


def ler_pagina(html: str, item: ItemLista, config: ConfigSumulasStf) -> PaginaSumula:
    """Lê a página individual; levanta ``ValueError`` se o título não confere com o item."""
    todas = secoes(html)
    if not todas:
        raise ValueError("página sem seção titulo/parCOM")
    titulo = todas[0].titulo
    if re.match(rf"{re.escape(config.rotulo)}\s+{item.numero}(?!\d)", titulo) is None:
        raise ValueError(f"título não confere com a súmula {item.numero}: {titulo!r}")
    texto = aparar_pontas(texto_html_v1(todas[0].conteudo_html))
    marca_no_texto: str | None = None
    if item.marca is not None and texto.endswith(item.marca):
        texto = aparar_pontas(texto[: -len(item.marca)])
        marca_no_texto = item.marca
    demais: dict[str, str] = {}
    for secao in todas[1:]:
        chave = secao.titulo
        n = 2
        while chave in demais:
            chave = f"{secao.titulo} ({n})"
            n += 1
        demais[chave] = aparar_pontas(texto_html_v1(secao.conteudo_html))
    return PaginaSumula(titulo, texto, marca_no_texto, demais)


def situacao_de(item: ItemLista) -> str:
    """Literal de situação: a marca da lista ou ``Em vigor (lista oficial do STF)``."""
    return item.marca if item.marca is not None else SITUACAO_SEM_MARCA


def _impressao(texto: str) -> str:
    return "sha256:" + hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigSumulasStf) -> None:
    enderecos = json.dumps({"lista": config.url_lista})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.stf_paginas_sumulas",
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


def _campos(item: ItemLista, pagina: PaginaSumula) -> dict[str, Any]:
    return {
        "rotulo_lista": item.rotulo,
        "marca_lista": item.marca,
        "url": item.url,
        "titulo": pagina.titulo,
        "marca_no_texto": pagina.marca_no_texto,
        "secoes": pagina.secoes,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigSumulasStf,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta a lista e todas as páginas; diverge a contagem → para antes de gravar."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    try:
        resposta = _obter(cliente, config.url_lista)
        captura_lista = guardar(
            conexao, pasta_dados, config.fonte_id, config.url_lista, resposta, exec_id
        )
        itens = ler_lista(resposta.text, config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {"lista:sumula-item"},
            len(itens),
            captura_lista.id,
        )
        unicos: dict[int, ItemLista] = {}
        repetidos: list[ItemLista] = []
        for item in itens:
            if item.numero in unicos:
                repetidos.append(item)
            else:
                unicos[item.numero] = item
        lidas: list[tuple[ItemLista, PaginaSumula, int]] = []
        falhas: list[str] = []
        for item in unicos.values():
            pagina_http = _obter(cliente, item.url)
            captura = guardar(conexao, pasta_dados, config.fonte_id, item.url, pagina_http, exec_id)
            conexao.commit()
            try:
                lidas.append((item, ler_pagina(pagina_http.text, item, config), captura.id))
            except ValueError as erro:
                falhas.append(f"{item.numero}: {erro}")
        if falhas or len(lidas) != len(unicos):
            raise FonteInvalida(
                f"{len(lidas)} páginas lidas de {len(unicos)} itens da lista; falhas: {falhas}"
            )
        for item, pagina, captura_id in lidas:
            situacao = situacao_de(item)
            situacoes[situacao] += 1
            external_id = formar(TRIBUNAL, config.especie, str(item.numero))
            enunciado = registro.Enunciado(
                external_id,
                TRIBUNAL,
                config.especie,
                None,
                external_id.rsplit(":", 1)[1],
                config.fonte_id,
            )
            if pagina.enunciado:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    pagina.enunciado,
                    TEXTO_TIPO,
                    _campos(item, pagina),
                    captura_id,
                    exec_id,
                    situacao=situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura_id, exec_id, situacao=situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        for item in repetidos:
            contagens["itens_com_erro"] += 1
            if registro.registrar_rejeicao(
                conexao,
                "DUPLICIDADE",
                {
                    "motivo": f"súmula repetida na lista: {item.numero}",
                    "url": config.url_lista,
                    "item": {"rotulo": item.rotulo, "marca": item.marca, "url": item.url},
                    "url_mantida": unicos[item.numero].url,
                },
                exec_id,
                fonte_id=config.fonte_id,
                posicao=item.numero,
                impressao_item=_impressao(f"{item.rotulo}\n{item.url}"),
                captura_id=captura_lista.id,
            ):
                contagens["eventos_erro_novos"] += 1
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            config.especie,
            set(unicos),
            f"não aparece em {config.nome_lista}",
            (hoje or date.today()).isoformat(),
            f"fontes.{config.fonte_id}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["itens_na_lista"] = len(itens)
        contagens["sumulas_lidas"] = len(lidas)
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
        "marcas_no_texto": [i.numero for i, p, _ in lidas if p.marca_no_texto],
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigSumulasStf) -> dict[str, Any]:
    """Lê a lista e as páginas dos três primeiros itens, sem gravar no banco."""
    itens = ler_lista(_obter(cliente, config.url_lista).text, config)
    numeros = {i.numero for i in itens}
    maior = max(numeros)
    exemplos: list[dict[str, Any]] = []
    for item in itens[:3]:
        pagina = ler_pagina(_obter(cliente, item.url).text, item, config)
        exemplos.append(
            {
                "numero": item.numero,
                "url": item.url,
                "titulo": pagina.titulo,
                "enunciado": pagina.enunciado,
                "marca_no_texto": pagina.marca_no_texto,
                "secoes": list(pagina.secoes),
            }
        )
    return {
        "url": config.url_lista,
        "itens": len(itens),
        "numeros_distintos": len(numeros),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "marcas": dict(Counter(situacao_de(i) for i in itens)),
        "exemplos": exemplos,
    }
