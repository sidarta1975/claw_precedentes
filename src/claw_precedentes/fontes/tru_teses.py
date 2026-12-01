"""Gravação comum de páginas de itens numerados lidos por regra própria (teses e súmulas).

Cada página tem sua leitura (``tru5_teses``, ``tru6_teses``, ``trt6_teses``, ``tjmmg_sumulas``),
que devolve ``TeseLida``; este módulo grava todas do mesmo jeito, um pedido por coleta. Espécie
e tipo de texto vêm da configuração (padrão: ``TESE``).
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

ESPECIE = "TESE"
MODULO = "coleta"


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass
class TeseLida:
    """Tese lida: número (oficial ou do processo), texto, situação e campos da fonte."""

    posicao: int
    numero: str
    numero_oficial: int | None
    texto: str
    situacao: str
    campos: dict[str, Any] = field(default_factory=dict)
    erro: str | None = None


@dataclass(frozen=True)
class ConfigTeses:
    """Fonte de teses de uma TRU."""

    fonte_id: str
    tribunal: str
    url: str
    descricao: str
    metodo_texto: str
    ler: Callable[[str], list[TeseLida]]
    estrutura: frozenset[str]
    especie: str = ESPECIE
    texto_tipo: str = "TESE"


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTeses) -> None:
    enderecos = json.dumps({"pagina": config.url})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            f"fontes.{config.fonte_id.replace('-', '_')}",
            config.fonte_id,
            config.tribunal,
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
    config: ConfigTeses,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todas as teses da página (um único pedido)."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[str] = set()
    try:
        resposta = _obter(cliente, config.url)
        captura = guardar(conexao, pasta_dados, config.fonte_id, config.url, resposta, exec_id)
        conexao.commit()
        teses = config.ler(resposta.text)
        registro.conferir_estrutura(
            conexao, config.fonte_id, exec_id, set(config.estrutura), len(teses), captura.id
        )
        for tese in teses:
            if tese.erro is not None:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": tese.erro, "conteudo": tese.texto},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=tese.posicao,
                    impressao_item=_impressao(tese.erro, tese.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            if tese.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"tese repetida na página: {tese.numero}", "texto": tese.texto},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=tese.posicao,
                    impressao_item=_impressao(tese.numero, tese.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(tese.numero)
            situacoes[tese.situacao] += 1
            contagens["itens_lidos"] += 1
            external_id = formar(config.tribunal, config.especie, tese.numero)
            enunciado = registro.Enunciado(
                external_id, config.tribunal, config.especie, None, tese.numero, config.fonte_id
            )
            campos = {
                **tese.campos,
                "posicao_na_pagina": tese.posicao,
                "url_pagina": config.url,
                "metodo_texto": config.metodo_texto,
            }
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                tese.texto,
                config.texto_tipo,
                campos,
                captura.id,
                exec_id,
                situacao=tese.situacao,
            )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        oficiais = {t.numero_oficial for t in teses if t.numero_oficial is not None}
        saltos = registro.registrar_saltos(
            conexao,
            config.tribunal,
            config.especie,
            oficiais,
            f"não aparece na página de teses ({config.fonte_id})",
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
        "maior_numero": max(oficiais) if oficiais else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTeses) -> dict[str, Any]:
    """Lê a página e mostra totais e três teses, sem gravar no banco."""
    teses = config.ler(_obter(cliente, config.url).text)
    return {
        "url": config.url,
        "teses": len(teses),
        "repetidas": [n for n, q in Counter(t.numero for t in teses).items() if q > 1],
        "rejeitadas": [(t.posicao, t.erro) for t in teses if t.erro],
        "situacoes": dict(Counter(t.situacao for t in teses)),
        "exemplos": [{"numero": t.numero, "texto": t.texto[:300]} for t in teses[:3]],
    }
