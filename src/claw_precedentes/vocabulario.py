"""Leitura dos vocabulários do pandora_96 e das tabelas de conversão.

Os arquivos JSON ficam em ``claw_precedentes/vocabularios``. Nenhum valor é
inventado aqui: o que não está no vocabulário gera ``ValorForaDoVocabulario``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

PASTA = Path(__file__).parent / "vocabularios"

NOMES = (
    "court_name",
    "legal_case_type",
    "precedent_hierarchy",
    "legal_category_1",
    "legal_category_2",
    "precedent_status",
    "especie",
    "vinculantes",
)

_FAMILIAS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("STF", re.compile(r"STF")),
    ("STJ", re.compile(r"STJ")),
    ("TST", re.compile(r"TST")),
    ("TSE", re.compile(r"TSE")),
    ("STM", re.compile(r"STM")),
    ("TRF", re.compile(r"TRF\d")),
    ("TRT", re.compile(r"TRT\d{2}")),
    ("TRE", re.compile(r"TRE-[A-Z]{2}")),
    ("TNU", re.compile(r"TNU")),
    ("TRU", re.compile(r"TRU\d")),
    ("TJM", re.compile(r"TJM(MG|RS|SP)")),
    ("TJ", re.compile(r"TJ[A-Z]{2,3}")),
)


class ValorForaDoVocabulario(ValueError):
    """Valor que não existe no vocabulário consultado."""


@dataclass(frozen=True)
class Valor:
    codigo: str
    nome: str
    disponivel_no_pandora: bool


@dataclass(frozen=True)
class Vocabulario:
    nome: str
    versao: str
    origem: str
    valores: tuple[Valor, ...]

    def codigos(self) -> tuple[str, ...]:
        return tuple(v.codigo for v in self.valores)

    def contem(self, codigo: str) -> bool:
        return any(v.codigo == codigo for v in self.valores)

    def exigir(self, codigo: str) -> Valor:
        for v in self.valores:
            if v.codigo == codigo:
                return v
        raise ValorForaDoVocabulario(f"{codigo!r} não existe em {self.nome}")

    def disponivel_no_pandora(self, codigo: str) -> bool:
        return self.exigir(codigo).disponivel_no_pandora


@dataclass(frozen=True)
class Conversao:
    especie: str
    familia: str
    legal_case_type: str | None
    precedent_hierarchy: str | None
    motivo: str | None


def ler_json(nome: str) -> dict[str, Any]:
    dados: dict[str, Any] = json.loads((PASTA / f"{nome}.json").read_text(encoding="utf-8"))
    return dados


@cache
def carregar(nome: str) -> Vocabulario:
    """Carrega um vocabulário pelo nome do campo (ex.: ``court_name``)."""
    if nome not in NOMES:
        raise ValorForaDoVocabulario(f"vocabulário desconhecido: {nome!r}")
    dados = ler_json(nome)
    valores = tuple(
        Valor(
            codigo=str(v["codigo"]),
            nome=str(v["nome"]),
            disponivel_no_pandora=bool(v.get("disponivel_no_pandora", True)),
        )
        for v in dados["valores"]
    )
    codigos = [v.codigo for v in valores]
    if len(codigos) != len(set(codigos)):
        raise ValueError(f"códigos repetidos em {nome}")
    return Vocabulario(nome, str(dados["versao"]), str(dados["origem"]), valores)


def familia_do_tribunal(court_name: str) -> str:
    """Família do tribunal (STF, STJ, TRF, TJ, TJM...) a partir do ``court_name``."""
    carregar("court_name").exigir(court_name)
    for familia, padrao in _FAMILIAS:
        if padrao.fullmatch(court_name):
            return familia
    raise ValorForaDoVocabulario(f"sem família para {court_name!r}")


@cache
def _tabela_especie() -> dict[tuple[str, str], Conversao]:
    dados = ler_json("conversao_especie")
    tabela: dict[tuple[str, str], Conversao] = {}
    for e in dados["entradas"]:
        c = Conversao(
            especie=e["especie"],
            familia=e["familia"],
            legal_case_type=e["legal_case_type"],
            precedent_hierarchy=e["precedent_hierarchy"],
            motivo=e["motivo"],
        )
        chave = (c.especie, c.familia)
        if chave in tabela:
            raise ValueError(f"entrada repetida em conversao_especie: {chave}")
        tabela[chave] = c
    return tabela


def converter_especie(especie: str, familia: str) -> Conversao:
    """Converte espécie + família para os campos do pandora_96.

    Campos ``None`` vêm sempre com ``motivo`` explicando por quê.
    """
    carregar("especie").exigir(especie)
    try:
        return _tabela_especie()[(especie, familia)]
    except KeyError:
        raise ValorForaDoVocabulario(
            f"sem conversão para espécie {especie!r} na família {familia!r}"
        ) from None


def _normalizar_situacao(texto: str) -> str:
    """Minúsculas, espaços juntados e sem parêntese inicial, só para casar prefixos."""
    return " ".join(texto.lstrip(" (").split()).casefold()


def prefixo_de_situacao(familia: str, situacao_fonte: str) -> str | None:
    """Prefixo mais longo da tabela ``prefixos`` que começa a situação, ou ``None``."""
    prefixos: dict[str, str] = ler_json("conversao_situacao").get("prefixos", {}).get(familia, {})
    normal = _normalizar_situacao(situacao_fonte)
    casados = [p for p in prefixos if normal.startswith(p.casefold())]
    return max(casados, key=len) if casados else None


def tem_raiz_de_situacao(familia: str, situacao_fonte: str) -> bool:
    """A situação começa por uma raiz conhecida (``raizes_situacao``) da família."""
    raizes: list[str] = ler_json("conversao_situacao").get("raizes_situacao", {}).get(familia, [])
    normal = _normalizar_situacao(situacao_fonte)
    return any(normal.startswith(r.casefold()) for r in raizes)


def converter_situacao(familia: str, situacao_fonte: str) -> str | None:
    """Situação da fonte → ``precedent_status``; ``None`` se a tabela não tem a situação.

    Primeiro o literal exato (``familias``); depois, se a família tiver, o prefixo mais
    longo (``prefixos``), comparado sem diferença de maiúsculas e de espaços.
    """
    dados = ler_json("conversao_situacao")
    familias: dict[str, dict[str, str | None]] = dados["familias"]
    if familia not in familias:
        raise ValorForaDoVocabulario(f"sem tabela de situação para {familia!r}")
    if situacao_fonte in familias[familia]:
        valor = familias[familia][situacao_fonte]
    else:
        prefixo = prefixo_de_situacao(familia, situacao_fonte)
        valor = None if prefixo is None else dados["prefixos"][familia][prefixo]
    if valor is not None:
        carregar("precedent_status").exigir(valor)
    return valor
