"""Leitura comum das páginas de súmulas e de teses jurídicas prevalecentes do TRT4.

As duas páginas (``/portais/trt4/sumulas`` e ``/portais/trt4/tese-juridica-prevalecente``)
usam o mesmo modelo, um bloco por item:

- ``div.tituloOrientacao``: "<Rótulo> nº <n> - <título>" (o título vai para os campos);
- ``span.statusOrientacao`` e links seguintes no cabeçalho: um ou mais parênteses, como
  "(Revisada pela Súmula nº 61) (Cancelada pela Resolução Administrativa nº 27/2024 …)";
  a situação literal é o último parêntese (regra do TST, brief 010), e o cabeçalho inteiro
  vai para ``cabecalho_situacao``; sem cabeçalho, ``SITUACAO_SEM_MARCA``;
- primeiro ``span.textoOrientacao`` dentro de um ``div`` simples: o enunciado
  (``html_v1`` + pontas);
- ``div.textoOrientacaoContainer``: ato e publicação, para os campos.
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

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TRT04"
MODULO = "coleta"
URL_BASE = "https://www.trt4.jus.br/portais/trt4/"
SITUACAO_SEM_MARCA = "Sem marca de situação na página do TRT4"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
TEXTO_TIPO = "ENUNCIADO"

_BLOCO = re.compile(r'<div class="tituloOrientacao"[^>]*>(.*?)</div>', re.S)
_TITULO = re.compile(r"(.+?)\s+nº\s+(\d+)\s*-\s*(.*)", re.S)
_TEXTO = re.compile(r'<div>\s*<span class="textoOrientacao">(.*?)</span>\s*</div>', re.S)
_PUBLICACAO = re.compile(r'<div class="textoOrientacaoContainer">(.*?)</div>', re.S)


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigOrientacoes:
    """O que muda entre súmulas e teses."""

    fonte_id: str
    especie: str
    caminho: str
    rotulo: str
    descricao: str

    @property
    def url(self) -> str:
        """Endereço da página."""
        return URL_BASE + self.caminho


@dataclass(frozen=True)
class Item:
    """Item lido: número, título, situação, texto e publicação."""

    posicao: int
    numero: int
    titulo: str
    situacao: str
    cabecalho: str
    texto: str
    publicacao: tuple[str, ...]


def ultimo_parentese(texto: str) -> str:
    """Último parêntese de nível superior do texto; sem parêntese, o próprio texto."""
    grupos: list[str] = []
    nivel = 0
    inicio = 0
    for i, c in enumerate(texto):
        if c == "(":
            if nivel == 0:
                inicio = i
            nivel += 1
        elif c == ")" and nivel:
            nivel -= 1
            if nivel == 0:
                grupos.append(texto[inicio : i + 1])
    return grupos[-1] if grupos else texto


def _espacos(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(fragmento)).strip()


def ler_pagina(html: str, config: ConfigOrientacoes) -> tuple[list[Item], list[tuple[int, str]]]:
    """Itens da página e blocos rejeitados (posição, motivo)."""
    blocos = list(_BLOCO.finditer(html))
    if not blocos:
        raise FonteInvalida("página sem div.tituloOrientacao")
    itens: list[Item] = []
    rejeitados: list[tuple[int, str]] = []
    for posicao, bloco in enumerate(blocos, start=1):
        fim = blocos[posicao].start() if posicao < len(blocos) else len(html)
        resto = html[bloco.end() : fim]
        titulo = _TITULO.match(_espacos(bloco.group(1)))
        texto = _TEXTO.search(resto)
        if titulo is None or titulo.group(1) != config.rotulo or texto is None:
            rejeitados.append((posicao, f"bloco fora do padrão: {_espacos(bloco.group(1))[:80]}"))
            continue
        cabecalho = _espacos(resto[: texto.start()])
        situacao = ultimo_parentese(cabecalho) if cabecalho else SITUACAO_SEM_MARCA
        publicacao = tuple(
            p for p in (_espacos(m.group(1)) for m in _PUBLICACAO.finditer(resto)) if p
        )
        itens.append(
            Item(
                posicao,
                int(titulo.group(2)),
                titulo.group(3).strip(),
                situacao,
                cabecalho,
                aparar_pontas(texto_html_v1(texto.group(1))),
                publicacao,
            )
        )
    return itens, rejeitados


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigOrientacoes) -> None:
    enderecos = json.dumps({"pagina": config.url})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.trt4_orientacoes",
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
    config: ConfigOrientacoes,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todos os itens da página (um único pedido)."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente, config.url)
        captura = guardar(conexao, pasta_dados, config.fonte_id, config.url, resposta, exec_id)
        conexao.commit()
        itens, rejeitados = ler_pagina(resposta.text, config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {"html:tituloOrientacao"},
            len(itens) + len(rejeitados),
            captura.id,
        )
        for posicao, motivo in rejeitados:
            contagens["itens_com_erro"] += 1
            if registro.registrar_rejeicao(
                conexao,
                "QUEBRA_COLETA",
                {"motivo": motivo},
                exec_id,
                fonte_id=config.fonte_id,
                posicao=posicao,
                impressao_item=_impressao(motivo),
                captura_id=captura.id,
            ):
                contagens["eventos_erro_novos"] += 1
        for item in itens:
            if item.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"número repetido na página: {item.numero}"},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=item.posicao,
                    impressao_item=_impressao(item.titulo, item.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(item.numero)
            situacoes[item.situacao] += 1
            external_id = formar(TRIBUNAL, config.especie, str(item.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, str(item.numero), config.fonte_id
            )
            campos = {
                "titulo": item.titulo,
                "cabecalho_situacao": item.cabecalho,
                "publicacao": list(item.publicacao),
                "posicao_na_pagina": item.posicao,
                "url_pagina": config.url,
                "metodo_texto": METODO_TEXTO,
                "corte_pontas": CORTE_PONTAS,
            }
            if item.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    item.texto,
                    TEXTO_TIPO,
                    campos,
                    captura.id,
                    exec_id,
                    situacao=item.situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=item.situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            config.especie,
            vistos,
            f"não aparece na página {config.caminho} do TRT4",
            (hoje or date.today()).isoformat(),
            f"fontes.{config.fonte_id}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["itens_lidos"] = len(vistos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(
            conexao, exec_id, MODULO, config.fonte_id, dict(contagens), _descrever_erro(erro)
        )
        raise
    execucao.concluir(conexao, exec_id, MODULO, config.fonte_id, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": config.url,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigOrientacoes) -> dict[str, Any]:
    """Lê a página e mostra totais e três itens, sem gravar no banco."""
    itens, rejeitados = ler_pagina(_obter(cliente, config.url).text, config)
    numeros = {i.numero for i in itens}
    maior = max(numeros) if numeros else 0
    return {
        "url": config.url,
        "itens": len(itens),
        "maior_numero": maior or None,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "rejeitados": rejeitados,
        "situacoes": dict(Counter(i.situacao for i in itens)),
        "exemplos": [{"numero": i.numero, "texto": i.texto} for i in itens[:3]],
    }
