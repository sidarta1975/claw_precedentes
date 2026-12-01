"""Leitura comum do Livro de Súmulas, OJs e PNs do TST (versão RTF oficial).

A página ``livro-de-sumulas-ojs-e-pns`` dá o link "Versão RTF". O RTF vira texto pela
regra ``rtf_v1``. Cada item começa num cabeçalho ``SUM-7``, ``OJ-SDI1-1``, ``PN-3``…
(rótulo, número, título e parênteses de situação). O enunciado são os parágrafos seguintes
até a primeira linha vazia, ``Histórico:``, o próximo cabeçalho ou o índice remissivo,
com corte só das pontas. O histórico vai para ``campos_fonte_json``.

Situação: o último parêntese do cabeçalho que casa um prefixo da família ``TST`` em
``conversao_situacao.json``; sem nenhum, ``Sem marca de situação no Livro do TST``.
Parêntese que começa por uma raiz de situação sem prefixo na tabela vira ``QUEBRA_COLETA``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter, defaultdict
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
from claw_precedentes.extracao_rtf import METODO_RTF, texto_rtf_v1
from claw_precedentes.identificador import formar
from claw_precedentes.vocabulario import prefixo_de_situacao, tem_raiz_de_situacao

log = logging.getLogger(__name__)

TRIBUNAL = "TST"
FAMILIA = "TST"
MODULO = "coleta"
URL_PAGINA = "https://www.tst.jus.br/livro-de-sumulas-ojs-e-pns"
SITUACAO_SEM_MARCA = "Sem marca de situação no Livro do TST"
METODO_TEXTO = f"{METODO_RTF}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
TEXTO_TIPO = "ENUNCIADO"
NOME_LISTA = "Livro de Súmulas, OJs e PNs do TST"

ROTULOS: dict[str, tuple[str, str | None]] = {
    "SUM": ("SUMULA", None),
    "OJ-TP/OE": ("OJ", "PLENO"),
    "OJ-SDI1": ("OJ", "SDI1"),
    "OJ-SDI1T": ("OJ", "SDI1T"),
    "OJ-SDI2": ("OJ", "SDI2"),
    "OJ-SDC": ("OJ", "SDC"),
    "PN": ("PRECEDENTE_NORMATIVO", None),
}
"""Rótulo do Livro → (espécie, órgão). Tabela fixa; OJ com rótulo fora dela é erro."""

_ROTULOS_ORDEM = sorted([*ROTULOS, "IRR"], key=len, reverse=True)
_CABECALHO = re.compile(
    r"^[ \t\xa0]*(" + "|".join(re.escape(r) for r in _ROTULOS_ORDEM) + r")-(\d+)(?!\d)"
)
_OJ_QUALQUER = re.compile(r"^[ \t\xa0]*(OJ-[A-Z0-9/]+)-(\d+)(?!\d)")
_LINK_RTF = re.compile(r'<a\b[^>]*href="([^"]+)"[^>]*>\s*Versão RTF\s*</a>', re.I)
_REVISAO = re.compile(rb"\\revtim\\yr(\d+)\\mo(\d+)\\dy(\d+)(?:\\hr(\d+))?(?:\\min(\d+))?")
_POSITIVO_NEGATIVO = re.compile(r"\((positivo|negativo)\)", re.I)


class FonteInvalida(RuntimeError):
    """O Livro não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ItemLivro:
    """Item do Livro: rótulo, número, linha, cabeçalho, enunciado, histórico e situação."""

    rotulo: str
    numero: int
    linha: int
    cabecalho: str
    texto: str
    historico: str | None
    situacao: str
    marca_no_texto: str | None
    situacoes_fora_da_tabela: tuple[str, ...]
    ex_referencias: tuple[str, ...]
    positivo_negativo: str | None

    @property
    def chave(self) -> str:
        """``SUM-7``, ``OJ-SDI1-1``…"""
        return f"{self.rotulo}-{self.numero}"


@dataclass(frozen=True)
class LeituraLivro:
    """Itens lidos e cabeçalhos de OJ com rótulo fora da tabela (linha, cabeçalho)."""

    itens: tuple[ItemLivro, ...]
    rotulos_desconhecidos: tuple[tuple[int, str], ...]


@dataclass(frozen=True)
class ConfigLivro:
    """O que muda entre súmulas, OJs e precedentes normativos."""

    fonte_id: str
    rotulos: tuple[str, ...]
    descricao: str
    registra_rotulos_desconhecidos: bool = False


def parenteses(texto: str) -> list[str]:
    """Parênteses de primeiro nível do texto, com os parênteses, na ordem."""
    achados: list[str] = []
    profundidade = 0
    inicio = 0
    for i, c in enumerate(texto):
        if c == "(":
            if profundidade == 0:
                inicio = i
            profundidade += 1
        elif c == ")" and profundidade:
            profundidade -= 1
            if profundidade == 0:
                achados.append(texto[inicio : i + 1])
    return achados


def situacao_do_cabecalho(cabecalho: str) -> tuple[str, tuple[str, ...]]:
    """(situação literal, parênteses com raiz de situação fora da tabela)."""
    candidatas: list[str] = []
    fora: list[str] = []
    for p in parenteses(cabecalho):
        if prefixo_de_situacao(FAMILIA, p) is not None:
            candidatas.append(p)
        elif tem_raiz_de_situacao(FAMILIA, p):
            fora.append(p)
    return (candidatas[-1] if candidatas else SITUACAO_SEM_MARCA), tuple(fora)


def _inicio_do_indice(linhas: list[str], primeiro: int) -> int:
    for i in range(primeiro, len(linhas)):
        if linhas[i].strip().casefold() == "índice remissivo":
            return i
    raise FonteInvalida("Livro sem o título 'Índice Remissivo' depois do primeiro item")


def _e_cabecalho(linha: str) -> bool:
    return _CABECALHO.match(linha) is not None or _OJ_QUALQUER.match(linha) is not None


def _bloco(linhas: list[str], inicio: int, fim: int) -> tuple[list[str], int]:
    """Linhas não vazias a partir de ``inicio`` até linha vazia, cabeçalho ou histórico."""
    i = inicio
    while i < fim and not linhas[i].strip():
        i += 1
    bloco: list[str] = []
    while i < fim:
        linha = linhas[i]
        if not linha.strip() or _e_cabecalho(linha):
            break
        if linha.strip().startswith("Histórico"):
            break
        bloco.append(linha)
        i += 1
    return bloco, i


def ler_livro(texto: str) -> LeituraLivro:
    """Itens do Livro, na ordem, antes do índice remissivo."""
    linhas = texto.split("\n")
    primeiro = next((i for i, linha in enumerate(linhas) if _CABECALHO.match(linha)), None)
    if primeiro is None:
        raise FonteInvalida("Livro sem nenhum cabeçalho de item (SUM-, OJ-, PN-)")
    fim = _inicio_do_indice(linhas, primeiro)
    itens: list[ItemLivro] = []
    desconhecidos: list[tuple[int, str]] = []
    for i in range(primeiro, fim):
        linha = linhas[i]
        achado = _CABECALHO.match(linha)
        if achado is None:
            outro = _OJ_QUALQUER.match(linha)
            if outro is not None:
                desconhecidos.append((i + 1, aparar_pontas(linha)))
            continue
        rotulo = achado.group(1)
        if rotulo == "IRR":
            continue
        cabecalho = aparar_pontas(linha)
        corpo: list[str] = []
        historico: list[str] = []
        corpo, j = _bloco(linhas, i + 1, fim)
        while j < fim and not linhas[j].strip():
            j += 1
        if j < fim and linhas[j].strip().startswith("Histórico"):
            historico = [linhas[j]]
            resto, _ = _bloco(linhas, j + 1, fim)
            historico.extend(resto)
        enunciado = aparar_pontas("\n".join(corpo))
        situacao, fora = situacao_do_cabecalho(linha[achado.end() :])
        marca: str | None = None
        if situacao != SITUACAO_SEM_MARCA and enunciado.endswith(situacao):
            enunciado = aparar_pontas(enunciado[: -len(situacao)])
            marca = situacao
        pn = _POSITIVO_NEGATIVO.search(cabecalho)
        itens.append(
            ItemLivro(
                rotulo=rotulo,
                numero=int(achado.group(2)),
                linha=i + 1,
                cabecalho=cabecalho,
                texto=enunciado,
                historico=aparar_pontas("\n".join(historico)) if historico else None,
                situacao=situacao,
                marca_no_texto=marca,
                situacoes_fora_da_tabela=fora,
                ex_referencias=tuple(p for p in parenteses(enunciado) if p.startswith("(ex-")),
                positivo_negativo=pn.group(1) if pn else None,
            )
        )
    return LeituraLivro(tuple(itens), tuple(desconhecidos))


def revisao_do_rtf(conteudo: bytes) -> str | None:
    """Data de revisão gravada no RTF (``\\revtim``), como ``AAAA-MM-DD HH:MM``."""
    achado = _REVISAO.search(conteudo)
    if achado is None:
        return None
    ano, mes, dia, hora, minuto = (int(g) if g else 0 for g in achado.groups())
    return f"{ano:04d}-{mes:02d}-{dia:02d} {hora:02d}:{minuto:02d}"


def link_rtf(html: str) -> str:
    """Endereço absoluto do link "Versão RTF" da página do Livro."""
    achado = _LINK_RTF.search(html)
    if achado is None:
        raise FonteInvalida("página do Livro sem o link 'Versão RTF'")
    href: str = achado.group(1)
    return urljoin(URL_PAGINA, href.replace("&amp;", "&"))


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigLivro) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA, "documento": "link 'Versão RTF' da página"})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tst_livro",
            config.fonte_id,
            TRIBUNAL,
            config.descricao,
            "RTF",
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


def _campos(item: ItemLivro, url_rtf: str, revisao: str | None) -> dict[str, Any]:
    return {
        "rotulo": item.chave,
        "cabecalho": item.cabecalho,
        "historico": item.historico,
        "ex_referencias": list(item.ex_referencias),
        "positivo_negativo": item.positivo_negativo,
        "marca_no_texto": item.marca_no_texto,
        "linha_no_texto_rtf": item.linha,
        "url_pagina": URL_PAGINA,
        "url_rtf": url_rtf,
        "revisao_rtf": revisao,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def _ler_documento(
    cliente: ClienteHttp,
) -> tuple[httpx.Response, str, httpx.Response]:
    pagina = _obter(cliente, URL_PAGINA)
    url_rtf = link_rtf(pagina.text)
    return pagina, url_rtf, _obter(cliente, url_rtf)


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigLivro,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta os itens do Livro com os rótulos da configuração."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    por_orgao: dict[str, dict[str, Any]] = {}
    erros: list[dict[str, Any]] = []
    saltos: dict[str, list[int]] = {}
    try:
        pagina, url_rtf, documento = _ler_documento(cliente)
        guardar(conexao, pasta_dados, config.fonte_id, URL_PAGINA, pagina, exec_id)
        captura = guardar(conexao, pasta_dados, config.fonte_id, url_rtf, documento, exec_id)
        conexao.commit()
        revisao = revisao_do_rtf(captura.conteudo)
        leitura = ler_livro(texto_rtf_v1(captura.conteudo))
        proprios = [i for i in leitura.itens if i.rotulo in config.rotulos]
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {f"rotulo:{i.rotulo}" for i in proprios},
            len(proprios),
            captura.id,
        )
        numeros: dict[str, set[int]] = defaultdict(set)
        for item in leitura.itens:
            if item.rotulo not in config.rotulos:
                continue
            especie, orgao = ROTULOS[item.rotulo]
            contagens["itens_lidos"] += 1
            motivo: str | None = None
            tipo_evento = "QUEBRA_COLETA"
            extra: dict[str, Any] = {}
            if item.numero in numeros[item.rotulo]:
                tipo_evento = "DUPLICIDADE"
                motivo = f"rótulo repetido no Livro: {item.chave}"
            elif item.situacoes_fora_da_tabela:
                motivo = "situação fora da tabela de prefixos"
                extra = {"situacoes": list(item.situacoes_fora_da_tabela)}
            numeros[item.rotulo].add(item.numero)
            if motivo is not None:
                contagens["itens_com_erro"] += 1
                erros.append({"rotulo": item.chave, "motivo": motivo, **extra})
                if registro.registrar_rejeicao(
                    conexao,
                    tipo_evento,
                    {"motivo": motivo, "cabecalho": item.cabecalho, "texto": item.texto, **extra},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=item.linha,
                    impressao_item=_impressao(item.cabecalho, item.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            situacoes[item.situacao] += 1
            external_id = formar(TRIBUNAL, especie, str(item.numero), orgao)
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, especie, orgao, str(item.numero), config.fonte_id
            )
            if item.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    item.texto,
                    TEXTO_TIPO,
                    _campos(item, url_rtf, revisao),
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
        if config.registra_rotulos_desconhecidos:
            for linha, cabecalho in leitura.rotulos_desconhecidos:
                contagens["itens_com_erro"] += 1
                erros.append({"linha": linha, "motivo": "rótulo de órgão fora da tabela"})
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": "rótulo de órgão fora da tabela", "cabecalho": cabecalho},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=linha,
                    impressao_item=_impressao(cabecalho),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
        hoje_iso = (hoje or date.today()).isoformat()
        for rotulo in config.rotulos:
            especie, orgao = ROTULOS[rotulo]
            lidos = numeros.get(rotulo, set())
            novos = registro.registrar_saltos(
                conexao,
                TRIBUNAL,
                especie,
                lidos,
                f"não aparece no {NOME_LISTA}",
                hoje_iso,
                f"fontes.{config.fonte_id}",
                orgao=orgao,
            )
            contagens["saltos_novos"] += len(novos)
            saltos[rotulo] = novos
            por_orgao[rotulo] = {
                "especie": especie,
                "orgao": orgao,
                "lidos": len(lidos),
                "maior_numero": max(lidos) if lidos else None,
                "ausentes": [n for n in range(1, max(lidos, default=0) + 1) if n not in lidos],
            }
        conexao.commit()
    except Exception as erro:
        execucao.falhar(
            conexao, exec_id, MODULO, config.fonte_id, dict(contagens), _descrever_erro(erro)
        )
        raise
    execucao.concluir(conexao, exec_id, MODULO, config.fonte_id, dict(contagens))
    maiores = [v["maior_numero"] for v in por_orgao.values() if v["maior_numero"] is not None]
    return {
        "execucao_id": exec_id,
        "url": url_rtf,
        "revisao_rtf": revisao,
        "maior_numero": max(maiores) if maiores else None,
        "contagens": dict(contagens),
        "por_orgao": por_orgao,
        "situacao": dict(situacoes),
        "marcas_no_texto": [i.chave for i in leitura.itens if i.marca_no_texto],
        "saltos_novos": saltos,
        "erros": erros,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigLivro) -> dict[str, Any]:
    """Lê a página e o RTF, sem gravar no banco: totais por órgão, situações e exemplos."""
    _, url_rtf, documento = _ler_documento(cliente)
    leitura = ler_livro(texto_rtf_v1(documento.content))
    itens = [i for i in leitura.itens if i.rotulo in config.rotulos]
    relatorio: dict[str, Any] = {
        "url_rtf": url_rtf,
        "revisao_rtf": revisao_do_rtf(documento.content),
        "por_orgao": {},
        "situacoes": dict(Counter(i.situacao for i in itens)),
        "situacoes_fora_da_tabela": [
            (i.chave, list(i.situacoes_fora_da_tabela)) for i in itens if i.situacoes_fora_da_tabela
        ],
        "rotulos_desconhecidos": list(leitura.rotulos_desconhecidos),
        "sem_texto": [i.chave for i in itens if not i.texto],
        "exemplos": [
            {"rotulo": i.chave, "cabecalho": i.cabecalho, "texto": i.texto, "situacao": i.situacao}
            for i in itens[:3]
        ],
    }
    for rotulo in config.rotulos:
        nums = [i.numero for i in itens if i.rotulo == rotulo]
        maior = max(nums, default=0)
        relatorio["por_orgao"][rotulo] = {
            "itens": len(nums),
            "distintos": len(set(nums)),
            "maior_numero": maior or None,
            "ausentes": [n for n in range(1, maior + 1) if n not in set(nums)],
        }
    return relatorio
