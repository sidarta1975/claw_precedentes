"""Fonte: temas representativos da TNU pela coleção oficial do CJF (páginas de 40).

Cada tema é uma ``table.auto-table`` com:

- cabeçalho ``th``: "Tema" / número, "Situação do tema" / literal, "Ramo do direito" / ramo;
- linhas rotuladas (``td.fundo_azul`` + valor): "Questão submetida a julgamento",
  "Tese firmada" e, às vezes, "Entendimento anterior" e "Repetitivo STJ/ Repercussão geral";
- tabela de processos: uma linha só de rótulos (``fundo_azul``) e as linhas de valores.

Texto (``html_v1`` + pontas): a tese firmada (``TESE``); sem tese, a questão submetida
(``QUESTAO``). O resto vai para ``campos_fonte_json``. A paginação usa o maior tamanho que a
própria página oferece (40) e termina na primeira página com menos de 40 temas.
"""

from __future__ import annotations

import hashlib
import json
import logging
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
ESPECIE = "TEMA_REPETITIVO"
MODULO = "coleta"
FONTE_ID = "tnu-temas"
URL_COLECAO = (
    "https://www.cjf.jus.br/cjf/corregedoria-da-justica-federal/"
    "turma-nacional-de-uniformizacao/temas-representativos"
)
TAMANHO_PAGINA = 40
MAX_PAGINAS = 100
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
NOME_LISTA = "coleção de temas representativos da TNU"
DESCRICAO = "TNU — temas representativos pela coleção oficial do CJF"
ROTULO_QUESTAO = "Questão submetida a julgamento"
ROTULO_TESE = "Tese firmada"


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class Tema:
    """Tema lido de uma tabela da coleção."""

    numero: int
    situacao: str
    ramo: str
    rotulados: dict[str, str]
    processos: tuple[dict[str, str], ...] = field(default=())

    @property
    def tipo_texto(self) -> str:
        """``TESE`` quando há tese firmada; senão ``QUESTAO``."""
        return "TESE" if self.rotulados.get(ROTULO_TESE) else "QUESTAO"

    @property
    def texto(self) -> str:
        """Tese firmada ou, sem ela, a questão submetida."""
        return self.rotulados.get(ROTULO_TESE) or self.rotulados.get(ROTULO_QUESTAO, "")


@dataclass
class _Celula:
    tag: str
    classes: tuple[str, ...]
    inicio: int
    html: str = ""


class _Tabelas(HTMLParser):
    """Tabelas ``auto-table``: linhas com as células (tag, classes, HTML interno)."""

    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonte = fonte
        self._inicios = [0]
        for i, c in enumerate(fonte):
            if c == "\n":
                self._inicios.append(i + 1)
        self.tabelas: list[list[list[_Celula]]] = []
        self._dentro = 0
        self._linha: list[_Celula] | None = None
        self._celula: _Celula | None = None

    def _pos(self) -> int:
        linha, coluna = self.getpos()
        return self._inicios[linha - 1] + coluna

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            classes_tabela = (dict(attrs).get("class") or "").split()
            if self._dentro:
                self._dentro += 1
            elif "auto-table" in classes_tabela:
                self._dentro = 1
                self.tabelas.append([])
            return
        if self._dentro != 1:
            return
        if tag == "tr":
            self._linha = []
        elif tag in ("td", "th") and self._linha is not None and self._celula is None:
            classes = tuple((dict(attrs).get("class") or "").split())
            inicio = self._pos() + len(self.get_starttag_text() or "")
            self._celula = _Celula(tag, classes, inicio)

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self._dentro:
            self._dentro -= 1
            return
        if self._dentro != 1:
            return
        if tag in ("td", "th") and self._celula is not None and self._celula.tag == tag:
            self._celula.html = self._fonte[self._celula.inicio : self._pos()]
            if self._linha is not None:
                self._linha.append(self._celula)
            self._celula = None
        elif tag == "tr" and self._linha is not None:
            self.tabelas[-1].append(self._linha)
            self._linha = None


def _texto(fragmento: str) -> str:
    return aparar_pontas(texto_html_v1(fragmento))


def _tema(linhas: list[list[_Celula]]) -> Tema:
    if not linhas or len(linhas[0]) < 6 or any(c.tag != "th" for c in linhas[0]):
        raise ValueError("tabela sem o cabeçalho Tema / Situação / Ramo")
    cabecalho = [_texto(c.html) for c in linhas[0]]
    if cabecalho[0] != "Tema" or cabecalho[2] != "Situação do tema":
        raise ValueError(f"cabeçalho fora do padrão: {cabecalho[:3]}")
    if not cabecalho[1].isdigit():
        raise ValueError(f"número de tema não numérico: {cabecalho[1]!r}")
    rotulados: dict[str, str] = {}
    processos: list[dict[str, str]] = []
    colunas: list[str] | None = None
    for linha in linhas[1:]:
        if all("fundo_azul" in c.classes for c in linha) and len(linha) > 2:
            colunas = [_texto(c.html) for c in linha]
            continue
        if len(linha) == 2 and "fundo_azul" in linha[0].classes:
            rotulo = _texto(linha[0].html)
            if rotulo in rotulados:
                raise ValueError(f"rótulo repetido: {rotulo!r}")
            rotulados[rotulo] = _texto(linha[1].html)
            continue
        if colunas is not None and len(linha) == len(colunas):
            processos.append({c: _texto(v.html) for c, v in zip(colunas, linha, strict=True)})
            continue
        raise ValueError(f"linha fora do padrão com {len(linha)} células")
    if ROTULO_QUESTAO not in rotulados:
        raise ValueError("tema sem 'Questão submetida a julgamento'")
    return Tema(int(cabecalho[1]), cabecalho[3], cabecalho[5], rotulados, tuple(processos))


@dataclass(frozen=True)
class LeituraPagina:
    """Temas lidos e tabelas rejeitadas (posição na página, motivo, conteúdo)."""

    temas: list[Tema]
    rejeitadas: list[tuple[int, str, str]]
    tabelas: int


def ler_pagina(html: str) -> LeituraPagina:
    """Lê as tabelas de tema de uma página da coleção."""
    leitor = _Tabelas(html)
    leitor.feed(html)
    leitor.close()
    temas: list[Tema] = []
    rejeitadas: list[tuple[int, str, str]] = []
    for posicao, linhas in enumerate(leitor.tabelas, start=1):
        try:
            temas.append(_tema(linhas))
        except ValueError as erro:
            conteudo = "\n".join(_texto(c.html) for linha in linhas for c in linha)
            rejeitadas.append((posicao, str(erro), conteudo))
    return LeituraPagina(temas, rejeitadas, len(leitor.tabelas))


def url_da_pagina(inicio: int) -> str:
    """Endereço de uma página da coleção (``TAMANHO_PAGINA`` temas a partir de ``inicio``)."""
    return f"{URL_COLECAO}?b_size:int={TAMANHO_PAGINA}&b_start:int={inicio}"


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"colecao": URL_COLECAO, "pagina": url_da_pagina(0)})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tnu_temas",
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


def _campos(tema: Tema, url: str) -> dict[str, Any]:
    return {
        "situacao_tema": tema.situacao,
        "ramo_do_direito": tema.ramo,
        "rotulados": {r: v for r, v in tema.rotulados.items()},
        "processos": list(tema.processos),
        "url_pagina": url,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def _paginas(
    cliente: ClienteHttp,
) -> list[tuple[str, httpx.Response, LeituraPagina]]:
    paginas: list[tuple[str, httpx.Response, LeituraPagina]] = []
    for indice in range(MAX_PAGINAS):
        url = url_da_pagina(indice * TAMANHO_PAGINA)
        resposta = _obter(cliente, url)
        leitura = ler_pagina(resposta.text)
        paginas.append((url, resposta, leitura))
        if leitura.tabelas < TAMANHO_PAGINA:
            return paginas
    raise FonteInvalida(f"mais de {MAX_PAGINAS} páginas de {TAMANHO_PAGINA} temas")


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas da coleção, página a página."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: dict[int, Tema] = {}
    try:
        paginas = _paginas(cliente)
        if not any(leitura.tabelas for _, _, leitura in paginas):
            raise FonteInvalida("coleção sem nenhuma tabela de tema")
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {
                f"rotulo:{r}"
                for _, _, leitura in paginas
                for t in leitura.temas
                for r in t.rotulados
            },
            sum(leitura.tabelas for _, _, leitura in paginas),
        )
        for indice_pagina, (url, resposta, leitura) in enumerate(paginas):
            captura = guardar(conexao, pasta_dados, FONTE_ID, url, resposta, exec_id)
            conexao.commit()
            for posicao, motivo, conteudo in leitura.rejeitadas:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": motivo, "conteudo": conteudo, "url": url},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=indice_pagina * TAMANHO_PAGINA + posicao,
                    impressao_item=_impressao(conteudo),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
            for tema in leitura.temas:
                contagens["temas_lidos"] += 1
                if tema.numero in vistos:
                    if vistos[tema.numero] == tema:
                        contagens["repetidos_identicos"] += 1
                        continue
                    contagens["itens_com_erro"] += 1
                    if registro.registrar_rejeicao(
                        conexao,
                        "DUPLICIDADE",
                        {"motivo": f"tema repetido com conteúdo diferente: {tema.numero}"},
                        exec_id,
                        fonte_id=FONTE_ID,
                        posicao=tema.numero,
                        impressao_item=_impressao(tema.texto, tema.situacao),
                        captura_id=captura.id,
                    ):
                        contagens["eventos_erro_novos"] += 1
                    continue
                vistos[tema.numero] = tema
                situacoes[tema.situacao] += 1
                tipos[tema.tipo_texto] += 1
                external_id = formar(TRIBUNAL, ESPECIE, str(tema.numero))
                enunciado = registro.Enunciado(
                    external_id, TRIBUNAL, ESPECIE, None, str(tema.numero), FONTE_ID
                )
                if tema.texto:
                    resultado = registro.registrar_versao(
                        conexao,
                        pasta_dados,
                        enunciado,
                        tema.texto,
                        tema.tipo_texto,
                        _campos(tema, url),
                        captura.id,
                        exec_id,
                        situacao=tema.situacao,
                    )
                else:
                    contagens["sem_texto"] += 1
                    resultado = registro.registrar_sem_texto(
                        conexao, enunciado, captura.id, exec_id, situacao=tema.situacao
                    )
                contagens["enunciados_novos"] += int(resultado.novo_enunciado)
                contagens["versoes_novas"] += int(resultado.nova_versao)
                contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            set(vistos),
            f"não aparece na {NOME_LISTA}",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["paginas"] = len(paginas)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_COLECAO,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê só a primeira página e mostra estrutura e três temas, sem gravar no banco."""
    leitura = ler_pagina(_obter(cliente, url_da_pagina(0)).text)
    return {
        "url": url_da_pagina(0),
        "tabelas": leitura.tabelas,
        "temas": len(leitura.temas),
        "rejeitadas": [(p, m) for p, m, _ in leitura.rejeitadas],
        "situacoes": dict(Counter(t.situacao for t in leitura.temas)),
        "exemplos": [
            {
                "numero": t.numero,
                "situacao": t.situacao,
                "tipo_texto": t.tipo_texto,
                "texto": t.texto,
                "rotulos": list(t.rotulados),
            }
            for t in leitura.temas[:3]
        ],
    }
