"""Leitura comum dos temas de IRDR e IAC do TRF4 (``controlador.php?acao=<tipo>_listar``).

A lista traz todos os temas numa página: uma ``table.tabela`` por tema, com rótulo em ``th``
e valor em ``td`` ("Número do Tema:", "Situação:", "Controvérsia:", "Tese Fixada:" …). A
linha "Datas:" tem duas linhas de células (rótulos e valores), lidas como pares.

Texto (``html_v1`` + pontas): "Tese Fixada" (``TESE``); vazia, "Controvérsia" (``QUESTAO``).
Situação: o valor literal de "Situação:".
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

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TRF4"
MODULO = "coleta"
URL_CONTROLADOR = "https://www.trf4.jus.br/trf4/controlador.php"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
ROTULO_NUMERO = "Número do Tema:"
ROTULO_SITUACAO = "Situação:"
ROTULO_TESE = "Tese Fixada:"
ROTULO_QUESTAO = "Controvérsia:"


class FonteInvalida(RuntimeError):
    """A lista não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    acao: str
    descricao: str

    @property
    def url_lista(self) -> str:
        """Endereço da lista de temas."""
        return f"{URL_CONTROLADOR}?acao={self.acao}"


@dataclass(frozen=True)
class Tema:
    """Tema lido: número, situação literal e campos rotulados (rótulo, valor)."""

    posicao: int
    numero: int
    situacao: str
    campos: tuple[tuple[str, str], ...]

    def valor(self, rotulo: str) -> str:
        """Valor do primeiro campo com o rótulo, ou vazio."""
        return next((v for r, v in self.campos if r == rotulo), "")

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, tese) se houver tese fixada; senão (``QUESTAO``, controvérsia)."""
        tese = self.valor(ROTULO_TESE)
        return ("TESE", tese) if tese else ("QUESTAO", self.valor(ROTULO_QUESTAO))


class _Tabelas(HTMLParser):
    """Linhas de cada ``table.tabela``: lista de células (tag, HTML interno)."""

    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonte = fonte
        self._inicios = [0]
        for i, c in enumerate(fonte):
            if c == "\n":
                self._inicios.append(i + 1)
        self.tabelas: list[list[list[tuple[str, str]]]] = []
        self._dentro = 0
        self._linha: list[tuple[str, str]] | None = None
        self._celula: tuple[str, int] | None = None

    def _pos(self) -> int:
        linha, coluna = self.getpos()
        return self._inicios[linha - 1] + coluna

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            if self._dentro:
                self._dentro += 1
            elif "tabela" in (dict(attrs).get("class") or "").split():
                self._dentro = 1
                self.tabelas.append([])
            return
        if self._dentro != 1:
            return
        if tag == "tr":
            self._linha = []
        elif tag in ("td", "th") and self._linha is not None and self._celula is None:
            self._celula = (tag, self._pos() + len(self.get_starttag_text() or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self._dentro:
            self._dentro -= 1
            return
        if self._dentro != 1:
            return
        if tag in ("td", "th") and self._celula is not None and self._celula[0] == tag:
            if self._linha is not None:
                self._linha.append((tag, self._fonte[self._celula[1] : self._pos()]))
            self._celula = None
        elif tag == "tr" and self._linha is not None:
            self.tabelas[-1].append(self._linha)
            self._linha = None


def _texto(fragmento: str) -> str:
    return aparar_pontas(texto_html_v1(fragmento))


def _rotulo(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(re.sub(r"(?i)<br\s*/?>", " ", fragmento))).strip()


def _tema(posicao: int, linhas: list[list[tuple[str, str]]]) -> Tema:
    campos: list[tuple[str, str]] = []
    pendentes: list[str] = []
    for linha in linhas:
        if linha and linha[0][0] == "th":
            rotulo = _rotulo(linha[0][1])
            valores = [c for c in linha[1:] if c[0] == "td"]
            if len(valores) == 1:
                campos.append((rotulo, _texto(valores[0][1])))
            else:
                pendentes = [f"{rotulo} {_texto(v[1])}" for v in valores]
        elif pendentes and len(linha) == len(pendentes):
            campos.extend((r, _texto(v[1])) for r, v in zip(pendentes, linha, strict=True))
            pendentes = []
        else:
            raise ValueError(f"linha fora do padrão com {len(linha)} células")
    dados = dict(campos)
    numero = dados.get(ROTULO_NUMERO, "")
    if not numero.isdigit():
        raise ValueError(f"número de tema fora do padrão: {numero!r}")
    if ROTULO_SITUACAO not in dados or ROTULO_QUESTAO not in dados:
        raise ValueError("tema sem 'Situação:' ou 'Controvérsia:'")
    return Tema(posicao, int(numero), dados[ROTULO_SITUACAO], tuple(campos))


def ler_lista(html: str) -> tuple[list[Tema], list[tuple[int, str, str]]]:
    """Temas da lista e tabelas rejeitadas (posição, motivo, conteúdo)."""
    leitor = _Tabelas(html)
    leitor.feed(html)
    leitor.close()
    temas: list[Tema] = []
    rejeitadas: list[tuple[int, str, str]] = []
    for posicao, linhas in enumerate(leitor.tabelas, start=1):
        try:
            temas.append(_tema(posicao, linhas))
        except ValueError as erro:
            conteudo = "\n".join(_texto(c[1]) for linha in linhas for c in linha)
            rejeitadas.append((posicao, str(erro), conteudo))
    if not leitor.tabelas:
        raise FonteInvalida("lista sem nenhuma table.tabela")
    return temas, rejeitadas


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTemas) -> None:
    enderecos = json.dumps({"lista": config.url_lista})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.trf4_temas",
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


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigTemas,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todos os temas da lista (um único pedido)."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente, config.url_lista)
        captura = guardar(
            conexao, pasta_dados, config.fonte_id, config.url_lista, resposta, exec_id
        )
        conexao.commit()
        temas, rejeitadas = ler_lista(resposta.text)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {f"rotulo:{r}" for t in temas for r, _ in t.campos},
            len(temas) + len(rejeitadas),
            captura.id,
        )
        for posicao, motivo, conteudo in rejeitadas:
            contagens["itens_com_erro"] += 1
            if registro.registrar_rejeicao(
                conexao,
                "QUEBRA_COLETA",
                {"motivo": motivo, "conteudo": conteudo},
                exec_id,
                fonte_id=config.fonte_id,
                posicao=posicao,
                impressao_item=_impressao(conteudo),
                captura_id=captura.id,
            ):
                contagens["eventos_erro_novos"] += 1
        for tema in temas:
            if tema.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"tema repetido na lista: {tema.numero}"},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=tema.posicao,
                    impressao_item=_impressao(*(v for _, v in tema.campos)),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(tema.numero)
            situacoes[tema.situacao] += 1
            contagens["temas_lidos"] += 1
            tipo, texto = tema.tipo_e_texto
            external_id = formar(TRIBUNAL, config.especie, str(tema.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, str(tema.numero), config.fonte_id
            )
            campos = {
                "campos": [{"rotulo": r, "valor": v} for r, v in tema.campos],
                "posicao_na_lista": tema.posicao,
                "url_lista": config.url_lista,
                "metodo_texto": METODO_TEXTO,
                "corte_pontas": CORTE_PONTAS,
            }
            if texto:
                tipos[tipo] += 1
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    texto,
                    tipo,
                    campos,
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
            config.especie,
            vistos,
            f"não aparece na lista de {config.especie} do TRF4",
            (hoje or date.today()).isoformat(),
            f"fontes.{config.fonte_id}",
        )
        contagens["saltos_novos"] = len(saltos)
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
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTemas) -> dict[str, Any]:
    """Lê a lista e mostra totais e três temas, sem gravar no banco."""
    temas, rejeitadas = ler_lista(_obter(cliente, config.url_lista).text)
    numeros = {t.numero for t in temas}
    maior = max(numeros) if numeros else 0
    return {
        "url": config.url_lista,
        "temas": len(temas),
        "maior_numero": maior or None,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "rejeitadas": [(p, m) for p, m, _ in rejeitadas],
        "situacoes": dict(Counter(t.situacao for t in temas)),
        "exemplos": [
            {"numero": t.numero, "situacao": t.situacao, "tipo_e_texto": t.tipo_e_texto}
            for t in temas[:3]
        ],
    }
