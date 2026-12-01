"""Fonte: súmulas do STM pela página oficial (``www.stm.jus.br/processos/sumulas``).

A página traz, dentro de ``div[itemprop=articleBody]``, para cada súmula:

1. cabeçalho ``<p>``: ``SÚMULA Nº <n> - [marca] (<publicação>)``. A marca ("Cancelada" ou
   nada) é a situação literal; o parêntese vai para ``campos_fonte_json.publicacao``;
2. verbete ``<p>``, guardado como publicado (aspas incluídas), pela regra ``html_v1`` com
   corte só nas pontas. Saem do texto apenas o rótulo inicial ``Texto anterior:``
   (``texto_anterior``) e um parêntese de publicação no fim (``(DJ…``, ``(DJe…``,
   ``(BJM…`` ou ``(Aprovada…``, com o ponto que o segue), que vai para
   ``publicacao_verbete``;
3. acordeão "Referências" opcional, cujas linhas vão para ``referencias``.

Súmula com estrutura fora desse padrão vira ``QUEBRA_COLETA``; número repetido,
``DUPLICIDADE``. Nada é adivinhado.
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
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar
from claw_precedentes.vocabulario import ler_json

log = logging.getLogger(__name__)

TRIBUNAL = "STM"
FAMILIA = "STM"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "stm-sumulas"
URL_PAGINA = "https://www.stm.jus.br/processos/sumulas"
SITUACAO_SEM_MARCA = "Sem marca de situação na página do STM"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
TEXTO_TIPO = "ENUNCIADO"
NOME_LISTA = "página oficial de súmulas do STM"
DESCRICAO = "STM — súmulas pela página oficial (www.stm.jus.br/processos/sumulas)"

_INICIO_CABECALHO = re.compile(r"SÚMULA\s+N\s*[º°o]", re.I)
_CABECALHO = re.compile(r"SÚMULA\s+N\s*[º°o]\s*(\d+)\s*-\s*(.*?)\s*(\(.*\))", re.I | re.S)
_TEXTO_ANTERIOR = re.compile(r"Texto anterior[ \xa0]*:[ \t\xa0]*")
_PUBLICACAO_FINAL = re.compile(r"[ \t\r\n\xa0]*(\((?:Aprovada|DJ|BJM)[^()]*\)\.?)\Z")
_VAZIAS = frozenset({"br", "hr", "img", "input", "meta", "link", "wbr", "source"})
_DIV_CORPO = re.compile(r'<div\b[^>]*itemprop="articleBody"', re.I)
_SELO = re.compile(r'<span\s+class="label[^"]*"\s*>([^<]*)</span>', re.I)


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class Referencia:
    """Linha do acordeão "Referências": texto, endereço (se houver) e sessão (se houver)."""

    texto: str
    url: str | None
    sessao: str | None


@dataclass(frozen=True)
class SumulaStm:
    """Súmula lida da página, com o verbete recortado e as demais partes."""

    posicao: int
    numero: int
    cabecalho: str
    marca: str
    publicacao: str
    texto: str
    texto_anterior: bool
    publicacao_verbete: str | None
    referencias: tuple[Referencia, ...]

    @property
    def situacao(self) -> str:
        """Literal de situação: a marca do cabeçalho ou ``SITUACAO_SEM_MARCA``."""
        return self.marca or SITUACAO_SEM_MARCA


@dataclass(frozen=True)
class ItemRejeitado:
    """Bloco da página que não segue o padrão (ou número repetido)."""

    tipo_evento: str
    posicao: int
    numero: int | None
    cabecalho: str
    motivo: str
    conteudo: str


@dataclass(frozen=True)
class LeituraPagina:
    """Resultado da leitura: súmulas, blocos rejeitados e selos do artigo (ex.: "Expirado")."""

    sumulas: list[SumulaStm]
    rejeitados: list[ItemRejeitado]
    selos: list[str] = field(default_factory=list)


@dataclass
class _Filho:
    tag: str
    inicio: int
    profundidade: int = 1


class _Corpo(HTMLParser):
    """Filhos diretos (``p`` e ``div``) de ``div[itemprop=articleBody]``, com o HTML interno."""

    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonte = fonte
        self._inicios_de_linha = [0]
        for i, c in enumerate(fonte):
            if c == "\n":
                self._inicios_de_linha.append(i + 1)
        self._divs_no_corpo = 0
        self.corpos_achados = 0
        self._filho: _Filho | None = None
        self.filhos: list[tuple[str, str]] = []

    def _posicao(self) -> int:
        linha, coluna = self.getpos()
        return self._inicios_de_linha[linha - 1] + coluna

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not self._divs_no_corpo:
            if tag == "div" and dict(attrs).get("itemprop") == "articleBody":
                self._divs_no_corpo = 1
                self.corpos_achados += 1
            return
        if self._filho is None:
            if tag in ("p", "div"):
                inicio = self._posicao() + len(self.get_starttag_text() or "")
                self._filho = _Filho(tag, inicio)
            elif tag not in _VAZIAS:
                self._filho = _Filho(tag, self._posicao() + len(self.get_starttag_text() or ""))
        elif tag == self._filho.tag:
            self._filho.profundidade += 1
        if tag == "div":
            self._divs_no_corpo += 1

    def handle_endtag(self, tag: str) -> None:
        if not self._divs_no_corpo:
            return
        if self._filho is not None and tag == self._filho.tag:
            self._filho.profundidade -= 1
            if not self._filho.profundidade:
                self.filhos.append((tag, self._fonte[self._filho.inicio : self._posicao()]))
                self._filho = None
        if tag == "div":
            self._divs_no_corpo -= 1

    def handle_data(self, data: str) -> None:
        if self._divs_no_corpo and self._filho is None and data.strip(" \t\r\n\xa0"):
            self.filhos.append(("#texto", data))


class _Linhas(HTMLParser):
    """Linhas ``tr`` de uma tabela: células em ``html_v1`` e o primeiro ``href`` da linha."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.linhas: list[tuple[list[str], str | None]] = []
        self._celulas: list[str] | None = None
        self._href: str | None = None
        self._celula: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._celulas, self._href = [], None
        elif tag in ("td", "th") and self._celulas is not None:
            self._celula = []
        elif tag == "a" and self._celulas is not None and self._href is None:
            self._href = dict(attrs).get("href")
        elif tag == "br" and self._celula is not None:
            self._celula.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._celula is not None and self._celulas is not None:
            self._celulas.append(aparar_pontas("".join(self._celula)))
            self._celula = None
        elif tag == "tr" and self._celulas is not None:
            self.linhas.append((self._celulas, self._href))
            self._celulas = None

    def handle_data(self, data: str) -> None:
        if self._celula is not None:
            self._celula.append(data)


def _texto(fragmento: str) -> str:
    return aparar_pontas(texto_html_v1(fragmento))


def referencias(fragmento: str) -> tuple[Referencia, ...]:
    """Linhas da tabela do acordeão "Referências" (o botão "Referências" não entra)."""
    leitor = _Linhas()
    leitor.feed(fragmento)
    leitor.close()
    saida: list[Referencia] = []
    for celulas, href in leitor.linhas:
        preenchidas = [c for c in celulas if c]
        if not preenchidas:
            continue
        url = urljoin(URL_PAGINA, href) if href else None
        sessao = preenchidas[1] if len(preenchidas) > 1 else None
        saida.append(Referencia(preenchidas[0], url, sessao))
    return tuple(saida)


def recortar_verbete(paragrafo: str) -> tuple[str, bool, str | None]:
    """(verbete, tinha "Texto anterior:", parêntese de publicação retirado do fim)."""
    texto = paragrafo
    anterior = _TEXTO_ANTERIOR.match(texto)
    if anterior is not None:
        texto = texto[anterior.end() :]
    publicacao: str | None = None
    final = _PUBLICACAO_FINAL.search(texto)
    if final is not None:
        publicacao = final.group(1)
        texto = texto[: final.start()]
    return aparar_pontas(texto), anterior is not None, publicacao


def _situacao_conhecida(marca: str) -> bool:
    """A marca (ou a ausência dela) está, literal, na família STM da tabela de situação."""
    familia: dict[str, Any] = ler_json("conversao_situacao")["familias"].get(FAMILIA, {})
    return (marca or SITUACAO_SEM_MARCA) in familia


def ler_pagina(html: str) -> LeituraPagina:
    """Lê a página oficial; estrutura geral fora do padrão levanta ``FonteInvalida``."""
    leitor = _Corpo(html)
    leitor.feed(html)
    leitor.close()
    if leitor.corpos_achados != 1:
        raise FonteInvalida(f"esperado 1 articleBody, achados {leitor.corpos_achados}")
    blocos: list[tuple[str, list[tuple[str, str]]]] = []
    for tag, interno in leitor.filhos:
        texto = _texto(interno) if tag != "#texto" else aparar_pontas(interno)
        if tag == "p" and _INICIO_CABECALHO.match(texto):
            blocos.append((texto, []))
        elif not blocos:
            if texto:
                raise FonteInvalida(f"conteúdo antes da primeira súmula: {texto[:80]!r}")
        elif texto or tag == "div":
            blocos[-1][1].append((tag, interno))
    if not blocos:
        raise FonteInvalida("página sem nenhum cabeçalho SÚMULA Nº")
    sumulas: list[SumulaStm] = []
    rejeitados: list[ItemRejeitado] = []
    vistos: set[int] = set()
    for posicao, (cabecalho, partes) in enumerate(blocos, start=1):
        conteudo = "\n".join(_texto(i) if t != "#texto" else i for t, i in partes)
        achado = _CABECALHO.fullmatch(cabecalho)
        numero = int(achado.group(1)) if achado else None
        motivo: str | None = None
        tipos = [t for t, _ in partes]
        if achado is None:
            motivo = "cabeçalho fora do padrão"
        elif tipos not in (["p"], ["p", "div"]):
            motivo = f"partes fora do padrão (verbete e referências): {tipos}"
        elif not _situacao_conhecida(aparar_pontas(achado.group(2))):
            motivo = f"situação fora da tabela: {achado.group(2)!r}"
        if motivo is not None or achado is None:
            rejeitados.append(
                ItemRejeitado(
                    "QUEBRA_COLETA",
                    posicao,
                    numero,
                    cabecalho,
                    motivo or "",
                    conteudo,
                )
            )
            continue
        assert numero is not None
        if numero in vistos:
            rejeitados.append(
                ItemRejeitado(
                    "DUPLICIDADE",
                    posicao,
                    numero,
                    cabecalho,
                    f"súmula repetida na página: {numero}",
                    conteudo,
                )
            )
            continue
        vistos.add(numero)
        texto, anterior, publicacao_verbete = recortar_verbete(_texto(partes[0][1]))
        sumulas.append(
            SumulaStm(
                posicao,
                numero,
                cabecalho,
                aparar_pontas(achado.group(2)),
                achado.group(3),
                texto,
                anterior,
                publicacao_verbete,
                referencias(partes[1][1]) if len(partes) > 1 else (),
            )
        )
    corpo = _DIV_CORPO.search(html)
    inicio_corpo = corpo.start() if corpo is not None else 0
    inicio_artigo = html.rfind("<article", 0, inicio_corpo)
    cabeca = html[inicio_artigo:inicio_corpo] if inicio_artigo >= 0 else ""
    selos = [aparar_pontas(s) for s in _SELO.findall(cabeca)]
    return LeituraPagina(sumulas, rejeitados, [s for s in selos if s])


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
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
            "fontes.stm_sumulas",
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


def _campos(sumula: SumulaStm, selos: list[str]) -> dict[str, Any]:
    return {
        "cabecalho": sumula.cabecalho,
        "marca_cabecalho": sumula.marca or None,
        "publicacao": sumula.publicacao,
        "texto_anterior": sumula.texto_anterior,
        "publicacao_verbete": sumula.publicacao_verbete,
        "referencias": [
            {"texto": r.texto, "url": r.url, "sessao": r.sessao} for r in sumula.referencias
        ],
        "selos_do_artigo": selos,
        "posicao_na_pagina": sumula.posicao,
        "url_pagina": URL_PAGINA,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas da página oficial (um único pedido)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    try:
        resposta = _obter(cliente, URL_PAGINA)
        captura = guardar(conexao, pasta_dados, FONTE_ID, URL_PAGINA, resposta, exec_id)
        conexao.commit()
        leitura = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"html:articleBody"},
            len(leitura.sumulas) + len(leitura.rejeitados),
            captura.id,
        )
        for sumula in leitura.sumulas:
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
                    _campos(sumula, leitura.selos),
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
        for item in leitura.rejeitados:
            contagens["itens_com_erro"] += 1
            if registro.registrar_rejeicao(
                conexao,
                item.tipo_evento,
                {
                    "motivo": item.motivo,
                    "numero": item.numero,
                    "cabecalho": item.cabecalho,
                    "conteudo": item.conteudo,
                },
                exec_id,
                fonte_id=FONTE_ID,
                posicao=item.posicao,
                impressao_item=_impressao(item.cabecalho, item.conteudo),
                captura_id=captura.id,
            ):
                contagens["eventos_erro_novos"] += 1
        numeros = {s.numero for s in leitura.sumulas}
        numeros |= {r.numero for r in leitura.rejeitados if r.numero is not None}
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            numeros,
            f"não aparece na {NOME_LISTA}",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["sumulas_lidas"] = len(leitura.sumulas)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_PAGINA,
        "maior_numero": max(numeros) if numeros else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "selos_do_artigo": leitura.selos,
        "saltos_novos": saltos,
        "erros": [
            {"posicao": r.posicao, "numero": r.numero, "motivo": r.motivo}
            for r in leitura.rejeitados
        ],
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a página e mostra contagens e três súmulas, sem gravar no banco."""
    leitura = ler_pagina(_obter(cliente, URL_PAGINA).text)
    numeros = {s.numero for s in leitura.sumulas}
    maior = max(numeros) if numeros else 0
    return {
        "url": URL_PAGINA,
        "sumulas": len(leitura.sumulas),
        "maior_numero": maior or None,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "marcas": dict(Counter(s.situacao for s in leitura.sumulas)),
        "selos_do_artigo": leitura.selos,
        "rejeitados": [
            {"posicao": r.posicao, "numero": r.numero, "motivo": r.motivo}
            for r in leitura.rejeitados
        ],
        "exemplos": [
            {
                "numero": s.numero,
                "situacao": s.situacao,
                "publicacao": s.publicacao,
                "texto": s.texto,
                "texto_anterior": s.texto_anterior,
                "publicacao_verbete": s.publicacao_verbete,
                "referencias": len(s.referencias),
            }
            for s in leitura.sumulas[:3]
        ],
    }
