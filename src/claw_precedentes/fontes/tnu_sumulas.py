"""Fonte: súmulas da TNU pela lista e pela página de cada súmula (CJF, ``phpdoc/virtus``).

A lista (``listaSumulas.php``) dá número, publicação e enunciado de todas as súmulas. A
página de cada súmula (``sumula.php?nsul=<n>``) traz os mesmos campos rotulados
(``span.label_pontilhada``) e mais precedentes e referência legislativa; o texto guardado
é o da página (regra 9 do ``AGENTS``), e o da lista serve de conferência.

Texto (``html_v1`` + pontas): o campo "Enunciado" inteiro, menos a nota de julgamento do
fim, que vai para ``nota_julgamento``. A nota começa no último trecho que abre com
"(A Turma Nacional de Uniformização", "(CANCELAMENTO:", "(REVOGAÇÃO:", "(ALTERAÇÃO:" ou,
sem parêntese, "CANCELAMENTO:", "REVOGAÇÃO:" ou "ALTERAÇÃO:".

Situação: a linha do campo "Data da Publicação" que começa por CANCELADA, ALTERADA ou
REVOGADA (com ou sem parêntese); havendo mais de uma, vale a última. Sem linha assim, a
situação é ``SITUACAO_SEM_MARCA``.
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

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TNU"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "tnu-sumulas"
URL_BASE = "https://www2.cjf.jus.br/phpdoc/virtus/"
URL_LISTA = URL_BASE + "listaSumulas.php"
SITUACAO_SEM_MARCA = "Sem marca de situação na lista da TNU"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
TEXTO_TIPO = "ENUNCIADO"
NOME_LISTA = "lista de súmulas da TNU"
DESCRICAO = "TNU — súmulas pela lista e pela página de cada súmula (CJF, phpdoc/virtus)"

_ROTULO_LISTA = re.compile(r"SÚMULA\s+(\d+)")
_MARCA = re.compile(r"\(?\s*(CANCELADA|ALTERADA|REVOGADA)\b", re.I)
_NOTA_PARENTESE = re.compile(
    r"\((?:A Turma Nacional de Uniformização|CANCELAMENTO:|REVOGAÇÃO:|ALTERAÇÃO:)"
)
_NOTA_SOLTA = re.compile(r"(?<=[.;])[ \t\xa0]+(?:CANCELAMENTO|REVOGAÇÃO|ALTERAÇÃO):")
_BR = re.compile(r"<br\s*/?>", re.I)


class FonteInvalida(RuntimeError):
    """Lista ou página sem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ItemLista:
    """Linha da lista: número, linhas de publicação e enunciado (já em ``html_v1``)."""

    numero: int
    publicacao: tuple[str, ...]
    enunciado: str


@dataclass(frozen=True)
class PaginaSumula:
    """Página de uma súmula: campos rotulados, texto recortado, nota e situação."""

    numero: int
    campos: dict[str, str]
    publicacao: tuple[str, ...]
    texto: str
    nota_julgamento: str | None
    marcas: tuple[str, ...] = field(default=())

    @property
    def situacao(self) -> str:
        """Última marca de situação da publicação, ou ``SITUACAO_SEM_MARCA``."""
        return self.marcas[-1] if self.marcas else SITUACAO_SEM_MARCA


class _Celulas(HTMLParser):
    """Linhas ``tr`` → HTML interno das células; ``td`` sem ``</td>`` fecha no ``</tr>``."""

    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonte = fonte
        self._inicios = [0]
        for i, c in enumerate(fonte):
            if c == "\n":
                self._inicios.append(i + 1)
        self.linhas: list[list[str]] = []
        self._linha: list[str] | None = None
        self._inicio_td: int | None = None

    def _pos(self) -> int:
        linha, coluna = self.getpos()
        return self._inicios[linha - 1] + coluna

    def _fechar_td(self) -> None:
        if self._inicio_td is not None and self._linha is not None:
            self._linha.append(self._fonte[self._inicio_td : self._pos()])
        self._inicio_td = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._fechar_td()
            self._linha = []
        elif tag == "td" and self._linha is not None:
            self._fechar_td()
            self._inicio_td = self._pos() + len(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "td":
            self._fechar_td()
        elif tag == "tr" and self._linha is not None:
            self._fechar_td()
            self.linhas.append(self._linha)
            self._linha = None


def _linhas(html: str) -> list[list[str]]:
    leitor = _Celulas(html)
    leitor.feed(html)
    leitor.close()
    return leitor.linhas


def _texto(fragmento: str) -> str:
    return aparar_pontas(texto_html_v1(fragmento))


def linhas_de_publicacao(fragmento: str) -> tuple[str, ...]:
    """Linhas não vazias da célula de publicação (separadas por ``<br>``)."""
    partes = (_texto(p) for p in _BR.split(fragmento))
    return tuple(p for p in partes if p)


def marcas_de_situacao(publicacao: tuple[str, ...]) -> tuple[str, ...]:
    """Linhas de publicação que começam por CANCELADA, ALTERADA ou REVOGADA."""
    return tuple(linha for linha in publicacao if _MARCA.match(linha))


def separar_nota(enunciado: str) -> tuple[str, str | None]:
    """(verbete, nota de julgamento do fim) pelo marcador de nota mais à esquerda no fim."""
    inicio: int | None = None
    achado = _NOTA_SOLTA.search(enunciado)
    if achado is not None:
        inicio = achado.start()
    for parentese in _NOTA_PARENTESE.finditer(enunciado):
        if inicio is None or parentese.start() < inicio:
            inicio = parentese.start()
        break
    if inicio is None:
        return enunciado, None
    return aparar_pontas(enunciado[:inicio]), aparar_pontas(enunciado[inicio:])


def ler_lista(html: str, rotulo_lista: re.Pattern[str] = _ROTULO_LISTA) -> list[ItemLista]:
    """Linhas da lista oficial, na ordem da página (``rotulo_lista`` acha o número)."""
    itens: list[ItemLista] = []
    for celulas in _linhas(html):
        if len(celulas) != 2:
            continue
        rotulo, *publicacao = _BR.split(celulas[0])
        achado = rotulo_lista.search(_texto(rotulo))
        if achado is None:
            raise FonteInvalida(f"linha da lista sem número: {_texto(rotulo)[:80]!r}")
        itens.append(
            ItemLista(
                int(achado.group(1)),
                linhas_de_publicacao("<br>".join(publicacao)),
                _texto(celulas[1]),
            )
        )
    if not itens:
        raise FonteInvalida("lista sem nenhum item")
    return itens


def ler_pagina(html: str, numero: int) -> PaginaSumula:
    """Lê a página da súmula; ``ValueError`` se faltar rótulo ou o número não conferir."""
    campos_html: dict[str, str] = {}
    pendente: str | None = None
    for celulas in _linhas(html):
        if len(celulas) != 1:
            continue
        celula = celulas[0]
        if "label_pontilhada" in celula:
            pendente = _texto(celula)
            continue
        if pendente is not None:
            campos_html[pendente] = celula
            pendente = None
    for rotulo in ("Súmula", "Enunciado", "Data da Publicação"):
        if rotulo not in campos_html:
            raise ValueError(f"página sem o campo {rotulo!r}")
    if _texto(campos_html["Súmula"]) != str(numero):
        raise ValueError(f"página não confere com a súmula {numero}")
    publicacao = linhas_de_publicacao(campos_html["Data da Publicação"])
    texto, nota = separar_nota(_texto(campos_html["Enunciado"]))
    outros = {
        r: _texto(v)
        for r, v in campos_html.items()
        if r not in ("Súmula", "Enunciado", "Data da Publicação")
    }
    return PaginaSumula(numero, outros, publicacao, texto, nota, marcas_de_situacao(publicacao))


def url_da_sumula(numero: int) -> str:
    """Endereço da página da súmula, sem identificador de sessão."""
    return f"{URL_BASE}sumula.php?nsul={numero}"


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"lista": URL_LISTA, "pagina": url_da_sumula(0)[:-1] + "<n>"})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tnu_sumulas",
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


def _sem_espacos(texto: str) -> str:
    return re.sub(r"[\s\xa0]+", "", texto)


def _campos(item: ItemLista, pagina: PaginaSumula, url: str) -> dict[str, Any]:
    return {
        "publicacao": list(pagina.publicacao),
        "marcas_de_situacao": list(pagina.marcas),
        "nota_julgamento": pagina.nota_julgamento,
        **{f"pagina:{r}": v for r, v in pagina.campos.items()},
        "url_pagina": url,
        "url_lista": URL_LISTA,
        "texto_lista_igual": separar_nota(item.enunciado)[0] == pagina.texto,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta a lista e a página de cada súmula."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    divergencias: list[int] = []
    so_espacos: list[int] = []
    try:
        resposta = _obter(cliente, URL_LISTA)
        captura_lista = guardar(conexao, pasta_dados, FONTE_ID, URL_LISTA, resposta, exec_id)
        conexao.commit()
        itens = ler_lista(resposta.text)
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"lista:SUMULA"},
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
                    {"motivo": f"súmula repetida na lista: {item.numero}"},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=item.numero,
                    impressao_item=_impressao(item.enunciado),
                    captura_id=captura_lista.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            unicos[item.numero] = item
        for numero, item in sorted(unicos.items()):
            url = url_da_sumula(numero)
            pagina_http = _obter(cliente, url)
            captura = guardar(conexao, pasta_dados, FONTE_ID, url, pagina_http, exec_id)
            conexao.commit()
            try:
                pagina = ler_pagina(pagina_http.text, numero)
            except ValueError as erro:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": str(erro), "url": url},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=numero,
                    impressao_item=_impressao(pagina_http.text),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            texto_lista = separar_nota(item.enunciado)[0]
            if texto_lista != pagina.texto:
                if _sem_espacos(texto_lista) == _sem_espacos(pagina.texto):
                    so_espacos.append(numero)
                else:
                    divergencias.append(numero)
            situacoes[pagina.situacao] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(numero), FONTE_ID
            )
            if pagina.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    pagina.texto,
                    TEXTO_TIPO,
                    _campos(item, pagina, url),
                    captura.id,
                    exec_id,
                    situacao=pagina.situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=pagina.situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
            contagens["sumulas_lidas"] += 1
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            set(unicos),
            f"não aparece na {NOME_LISTA}",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["itens_na_lista"] = len(itens)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_LISTA,
        "maior_numero": max(unicos) if unicos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
        "divergencias_lista_pagina": divergencias,
        "diferencas_so_de_espacos": so_espacos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a lista e as páginas das três primeiras súmulas, sem gravar no banco."""
    itens = ler_lista(_obter(cliente, URL_LISTA).text)
    numeros = {i.numero for i in itens}
    maior = max(numeros)
    exemplos = []
    for item in itens[:3]:
        pagina = ler_pagina(_obter(cliente, url_da_sumula(item.numero)).text, item.numero)
        exemplos.append(
            {
                "numero": item.numero,
                "situacao": pagina.situacao,
                "texto": pagina.texto,
                "nota_julgamento": pagina.nota_julgamento,
                "texto_lista_igual": separar_nota(item.enunciado)[0] == pagina.texto,
            }
        )
    return {
        "url": URL_LISTA,
        "itens": len(itens),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "marcas": dict(Counter(m for i in itens for m in marcas_de_situacao(i.publicacao))),
        "exemplos": exemplos,
    }
