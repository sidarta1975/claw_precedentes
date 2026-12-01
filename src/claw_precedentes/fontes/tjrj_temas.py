"""Fonte: IRDR e IAC do TJRJ pela API pública do Portal do Conhecimento.

A página "Portal dos Precedentes" liga a consulta ``www3.tjrj.jus.br/PortalConhecimento``,
cujos dados vêm de ``GET api/precedentes/obterPrecedentes<Irdr|Iac>?texto=`` (JSON, sem
sessão nem login). Cada item traz ``NumReper`` (número), ``Situacao``, ``Questao`` e
``TeseFirmada``.

Texto (``html_v1`` + pontas): ``TeseFirmada`` (``TESE``); vazia, ``Questao`` (``QUESTAO``).
Os demais campos vão para ``campos_fonte_json``.
"""

from __future__ import annotations

import hashlib
import json
import logging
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

TRIBUNAL = "TJRJ"
MODULO = "coleta"
URL_API = "https://www3.tjrj.jus.br/PortalConhecimento/api/precedentes/"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
SITUACAO_VAZIA = "Sem situação na API do TJRJ"


class FonteInvalida(RuntimeError):
    """A resposta não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    metodo: str
    descricao: str

    @property
    def url(self) -> str:
        """Endereço da consulta (todos os itens)."""
        return f"{URL_API}{self.metodo}?texto="


@dataclass(frozen=True)
class Tema:
    """Item lido da API."""

    numero: int
    situacao: str
    tipo_texto: str
    texto: str
    bruto: dict[str, Any]


def _texto(valor: object) -> str:
    return aparar_pontas(texto_html_v1(str(valor or "")))


def ler_resposta(dados: object) -> list[Tema]:
    """Itens da resposta; ``FonteInvalida`` se não for lista ou faltar ``NumReper``."""
    if not isinstance(dados, list):
        raise FonteInvalida("resposta não é uma lista")
    temas: list[Tema] = []
    for item in dados:
        if not isinstance(item, dict) or not isinstance(item.get("NumReper"), int):
            raise FonteInvalida(f"item sem NumReper inteiro: {str(item)[:120]}")
        tese = _texto(item.get("TeseFirmada"))
        tipo, texto = ("TESE", tese) if tese else ("QUESTAO", _texto(item.get("Questao")))
        situacao = str(item.get("Situacao") or "").strip() or SITUACAO_VAZIA
        temas.append(Tema(item["NumReper"], situacao, tipo, texto, item))
    return temas


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTemas) -> None:
    enderecos = json.dumps({"api": config.url})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tjrj_temas",
            config.fonte_id,
            TRIBUNAL,
            config.descricao,
            "JSON",
            enderecos,
            json.dumps({"robots_txt": True, "sessao": False}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigTemas,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todos os itens da API (um único pedido)."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente, config.url)
        captura = guardar(conexao, pasta_dados, config.fonte_id, config.url, resposta, exec_id)
        conexao.commit()
        lidos = ler_resposta(resposta.json())
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {f"campo:{k}" for t in lidos for k in t.bruto},
            len(lidos),
            captura.id,
        )
        for posicao, tema in enumerate(lidos, start=1):
            if tema.numero in vistos:
                contagens["itens_com_erro"] += 1
                impressao = hashlib.sha256(tema.texto.encode("utf-8")).hexdigest()
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"número repetido na API: {tema.numero}"},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=posicao,
                    impressao_item=f"sha256:{impressao}",
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(tema.numero)
            situacoes[tema.situacao] += 1
            contagens["temas_lidos"] += 1
            external_id = formar(TRIBUNAL, config.especie, str(tema.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, str(tema.numero), config.fonte_id
            )
            campos = {
                "item_api": tema.bruto,
                "url_api": config.url,
                "metodo_texto": METODO_TEXTO,
                "corte_pontas": CORTE_PONTAS,
            }
            if tema.texto:
                tipos[tema.tipo_texto] += 1
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    tema.texto,
                    tema.tipo_texto,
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
            f"não aparece na API de {config.especie} do TJRJ",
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
        "url": config.url,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTemas) -> dict[str, Any]:
    """Lê a API e mostra totais e três itens, sem gravar no banco."""
    temas = ler_resposta(_obter(cliente, config.url).json())
    numeros = {t.numero for t in temas}
    maior = max(numeros) if numeros else 0
    return {
        "url": config.url,
        "temas": len(temas),
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "situacoes": dict(Counter(t.situacao for t in temas)),
        "exemplos": [{"numero": t.numero, "texto": t.texto[:300]} for t in temas[:3]],
    }
