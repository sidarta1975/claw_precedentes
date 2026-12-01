"""Classificação por IA local de ``legal_category_1`` e ``legal_category_2`` (brief 031).

A IA nunca escreve nem altera texto jurídico: só escolhe valores dos vocabulários copiados do
``pandora_96`` e cita o trecho literal do enunciado que justifica a escolha. Tipo de ato e
hierarquia vêm de tabela fixa e nunca passam pela IA (regra 12).

Cada resposta é validada:
- ``legal_category_1`` no vocabulário;
- ``legal_category_2`` com 1 a 3 valores, todos no vocabulário;
- ``trecho`` presente, literalmente, no texto (sem diferença de espaços);
- ``confianca`` entre 0 e 1.

Resposta válida: uma linha em ``classificacao`` e um evento ``CLASSIFICACAO``. Resposta
inválida: só o evento ``CLASSIFICACAO`` com ``aceita`` falso e o motivo. Reclassificar nunca
apaga a anterior.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from claw_precedentes.banco.conexao import agora_utc
from claw_precedentes.comum.llm import json_reparo
from claw_precedentes.comum.llm.provedor import ProvedorLLM
from claw_precedentes.registro import gravar_evento
from claw_precedentes.vocabulario import ler_json

PROMPT_VERSAO = "cls_v1"
FERRAMENTA = "claw_precedentes.classificacao"
MAX_CATEGORIAS = 3


def _codigos(nome: str) -> list[str]:
    return [str(v["codigo"]) for v in ler_json(nome)["valores"]]


SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "legal_category_1": {"type": "string"},
        "legal_category_2": {"type": "array", "items": {"type": "string"}},
        "trecho": {"type": "string"},
        "confianca": {"type": "number"},
    },
    "required": ["legal_category_1", "legal_category_2", "trecho", "confianca"],
}


class ClassificacaoRejeitada(ValueError):
    """A resposta do modelo não passou na validação."""


@dataclass(frozen=True)
class Classificacao:
    """Resposta validada."""

    categoria_1: str
    categorias_2: list[str]
    trecho: str
    confianca: float


def montar_prompt(texto: str, tribunal: str, especie: str) -> str:
    """Prompt ``cls_v1``: vocabulários fechados, texto inteiro e saída em JSON."""
    return (
        "Você classifica enunciados de jurisprudência brasileira por área do direito.\n"
        "Responda só com JSON nos campos legal_category_1, legal_category_2, trecho e"
        " confianca.\n"
        f"- legal_category_1: exatamente um de: {', '.join(_codigos('legal_category_1'))}.\n"
        f"- legal_category_2: de 1 a {MAX_CATEGORIAS} valores, só desta lista, o mais central"
        f" primeiro: {', '.join(_codigos('legal_category_2'))}.\n"
        "- trecho: copie, sem alterar uma letra, a frase do enunciado que justifica a área.\n"
        "- confianca: número de 0 a 1.\n"
        "Não reescreva nem resuma o enunciado.\n"
        f"Tribunal: {tribunal}. Espécie: {especie}.\n"
        f"Enunciado:\n{texto}\n"
    )


def _espacos(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def validar(resposta: str, texto: str) -> Classificacao:
    """Valida a resposta do modelo contra os vocabulários e o texto."""
    dados = json_reparo.carregar(resposta)
    if dados is None:
        raise ClassificacaoRejeitada("resposta sem JSON legível")
    categoria_1 = dados.get("legal_category_1")
    if categoria_1 not in _codigos("legal_category_1"):
        raise ClassificacaoRejeitada(f"legal_category_1 fora do vocabulário: {categoria_1!r}")
    categorias_2 = dados.get("legal_category_2")
    if not isinstance(categorias_2, list) or not 1 <= len(categorias_2) <= MAX_CATEGORIAS:
        raise ClassificacaoRejeitada(f"legal_category_2 inválida: {categorias_2!r}")
    fora = [c for c in categorias_2 if c not in _codigos("legal_category_2")]
    if fora:
        raise ClassificacaoRejeitada(f"legal_category_2 fora do vocabulário: {fora}")
    trecho = dados.get("trecho")
    if not isinstance(trecho, str) or not trecho.strip():
        raise ClassificacaoRejeitada("trecho ausente")
    if _espacos(trecho) not in _espacos(texto):
        raise ClassificacaoRejeitada("trecho não está literalmente no enunciado")
    confianca = dados.get("confianca")
    if isinstance(confianca, bool) or not isinstance(confianca, int | float):
        raise ClassificacaoRejeitada(f"confianca inválida: {confianca!r}")
    if not 0 <= float(confianca) <= 1:
        raise ClassificacaoRejeitada(f"confianca fora de 0 a 1: {confianca!r}")
    return Classificacao(str(categoria_1), [str(c) for c in categorias_2], trecho, float(confianca))


@dataclass(frozen=True)
class Alvo:
    """Versão vigente de um enunciado, a classificar."""

    external_id: str
    versao_id: int
    court_name: str
    especie: str
    texto: str


def alvos(conexao: sqlite3.Connection, pasta_dados: Path) -> list[Alvo]:
    """Versões vigentes (última versão não marcada como erro), em ordem de ``external_id``."""
    erradas = {
        int(json.loads(d)["versao_id_errada"])
        for (d,) in conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'REVISAO_HUMANA'"
            " AND json_extract(dados_json, '$.versao_id_errada') IS NOT NULL"
        )
    }
    vigentes: dict[str, sqlite3.Row] = {}
    for linha in conexao.execute(
        "SELECT v.id, v.external_id, v.caminho_txt, e.court_name, e.especie"
        " FROM versao_enunciado v JOIN enunciado e ON e.external_id = v.external_id"
        " ORDER BY v.id"
    ):
        if linha["id"] not in erradas:
            vigentes[linha["external_id"]] = linha
    return [
        Alvo(
            ext,
            int(v["id"]),
            v["court_name"],
            v["especie"],
            (pasta_dados / v["caminho_txt"]).read_bytes().decode("utf-8"),
        )
        for ext, v in sorted(vigentes.items())
    ]


def amostra(todos: Iterable[Alvo], tamanho: int = 50) -> list[Alvo]:
    """Amostra reprodutível: os ``tamanho`` primeiros pelo sha256 do ``external_id``."""
    return sorted(todos, key=lambda a: hashlib.sha256(a.external_id.encode()).hexdigest())[:tamanho]


def classificar(
    conexao: sqlite3.Connection, provedor: ProvedorLLM, alvo: Alvo, execucao_id: str
) -> Classificacao | None:
    """Classifica um enunciado e grava; devolve a classificação ou ``None`` se rejeitada."""
    base = {
        "versao_id": alvo.versao_id,
        "modelo": provedor.identificador,
        "prompt_versao": PROMPT_VERSAO,
    }
    resposta = ""
    try:
        resposta = provedor.gerar(montar_prompt(alvo.texto, alvo.court_name, alvo.especie), SCHEMA)
        resultado = validar(resposta, alvo.texto)
    except (ClassificacaoRejeitada, RuntimeError) as erro:
        gravar_evento(
            conexao,
            "CLASSIFICACAO",
            {**base, "aceita": False, "motivo": str(erro), "resposta": resposta[:2000]},
            execucao_id,
            external_id=alvo.external_id,
        )
        conexao.commit()
        return None
    campos = {"legal_category_1": resultado.categoria_1, "legal_category_2": resultado.categorias_2}
    cursor = conexao.execute(
        "INSERT INTO classificacao (criado_em, modelo, prompt_versao, ferramenta, confianca,"
        " external_id, versao_id, campos_json, trechos_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            provedor.identificador,
            PROMPT_VERSAO,
            FERRAMENTA,
            resultado.confianca,
            alvo.external_id,
            alvo.versao_id,
            json.dumps(campos, ensure_ascii=False, sort_keys=True),
            json.dumps({"trecho": resultado.trecho}, ensure_ascii=False),
        ),
    )
    gravar_evento(
        conexao,
        "CLASSIFICACAO",
        {**base, "aceita": True, "classificacao_id": cursor.lastrowid, **campos},
        execucao_id,
        external_id=alvo.external_id,
    )
    conexao.commit()
    return resultado
