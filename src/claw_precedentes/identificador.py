"""Identificador estável dos enunciados (contrato v1).

Formato: ``TRIBUNAL:ESPECIE:NUMERO`` ou ``TRIBUNAL:ESPECIE:ORGAO:NUMERO`` quando a
espécie numera por órgão. Sem número: ``...:SN-AAAAMMDD-xxxxxxxx``.
Ver ``docs/contrato_identificador_v1.md``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import cache

from claw_precedentes.vocabulario import ValorForaDoVocabulario, carregar, ler_json

VERSAO_CONTRATO = "1"
_NUMERO = re.compile(r"0*(\d+)([A-Z]?)")
_SEM_NUMERO = re.compile(r"SN-(\d{8})-([0-9a-f]{8})")
_ORGAO = re.compile(r"[A-Z0-9]+")
_HEX = re.compile(r"(?:sha256:)?([0-9a-f]{64})")


class IdentificadorInvalido(ValueError):
    """Parte do identificador fora das regras do contrato."""

    def __init__(self, parte: str, valor: object, motivo: str) -> None:
        super().__init__(f"{parte} inválido ({valor!r}): {motivo}")
        self.parte = parte


@dataclass(frozen=True)
class PartesIdentificador:
    tribunal: str
    especie: str
    orgao: str | None
    numero: str
    sem_numero: bool


@cache
def _numera_por_orgao() -> dict[str, bool]:
    return {v["codigo"]: bool(v["numera_por_orgao"]) for v in ler_json("especie")["valores"]}


def normalizar_numero(texto: str) -> str:
    """``1.234``, ``01234`` e ``1234`` viram ``1234``; ``12-A`` vira ``12A``."""
    limpo = re.sub(r"[.\s\-]", "", str(texto)).upper()
    achado = _NUMERO.fullmatch(limpo)
    if not achado:
        raise IdentificadorInvalido("numero", texto, "esperado dígitos e, no máximo, uma letra")
    return achado.group(1) + achado.group(2)


def normalizar_orgao(texto: str) -> str:
    """``SDI-1`` vira ``SDI1``: maiúsculas, só letras e números, sem acento."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    limpo = re.sub(r"[^A-Za-z0-9]", "", sem_acento).upper()
    if not limpo:
        raise IdentificadorInvalido("orgao", texto, "vazio depois de normalizar")
    return limpo


def _validar(tribunal: str, especie: str, orgao: str | None) -> str | None:
    try:
        carregar("court_name").exigir(tribunal)
    except ValorForaDoVocabulario as erro:
        raise IdentificadorInvalido("tribunal", tribunal, "fora de court_name") from erro
    if especie not in _numera_por_orgao():
        raise IdentificadorInvalido("especie", especie, "fora de especie.json")
    if _numera_por_orgao()[especie]:
        if orgao is None:
            raise IdentificadorInvalido("orgao", orgao, f"{especie} numera por órgão")
        return normalizar_orgao(orgao)
    if orgao is not None:
        raise IdentificadorInvalido("orgao", orgao, f"{especie} não numera por órgão")
    return None


def _juntar(tribunal: str, especie: str, orgao: str | None, final: str) -> str:
    partes = [tribunal, especie] + ([orgao] if orgao else []) + [final]
    return ":".join(partes)


def formar(court_name: str, especie: str, numero: str, orgao: str | None = None) -> str:
    """Identificador de enunciado numerado."""
    orgao_n = _validar(court_name, especie, orgao)
    return _juntar(court_name, especie, orgao_n, normalizar_numero(numero))


def formar_sem_numero(
    court_name: str,
    especie: str,
    data_publicacao: date,
    sha256_primeira_redacao: str,
    orgao: str | None = None,
) -> str:
    """Identificador de enunciado sem número, fixado pela primeira redação."""
    orgao_n = _validar(court_name, especie, orgao)
    achado = _HEX.fullmatch(sha256_primeira_redacao)
    if not achado:
        raise IdentificadorInvalido("sha256", sha256_primeira_redacao, "esperado hash sha256")
    final = f"SN-{data_publicacao:%Y%m%d}-{achado.group(1)[:8]}"
    return _juntar(court_name, especie, orgao_n, final)


def ler(external_id: str) -> PartesIdentificador:
    """Separa e valida as partes de um identificador."""
    partes = external_id.split(":")
    if len(partes) not in (3, 4):
        raise IdentificadorInvalido("identificador", external_id, "esperado 3 ou 4 partes")
    tribunal, especie, *meio, final = partes
    orgao = meio[0] if meio else None
    orgao_n = _validar(tribunal, especie, orgao)
    if orgao is not None and orgao_n != orgao:
        raise IdentificadorInvalido("orgao", orgao, "não está normalizado")
    sem = _SEM_NUMERO.fullmatch(final)
    if sem:
        try:
            date(int(final[3:7]), int(final[7:9]), int(final[9:11]))
        except ValueError as erro:
            raise IdentificadorInvalido("numero", final, "data inválida") from erro
        return PartesIdentificador(tribunal, especie, orgao, final, True)
    if normalizar_numero(final) != final:
        raise IdentificadorInvalido("numero", final, "não está normalizado")
    return PartesIdentificador(tribunal, especie, orgao, final, False)
