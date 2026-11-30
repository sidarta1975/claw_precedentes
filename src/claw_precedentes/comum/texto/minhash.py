# copiado de jurimetria_comum/texto/minhash.py v0.2 em 2026-11-28 para claw_precedentes — não editar sem registrar divergência no CHANGELOG do projeto
# jurimetria_comum/texto/minhash.py — v0.2
# origem: cervello/src/cervello/core/dedupe.py (MinHash), copiado em 2026-10-21 e generalizado:
# sem Config nem registro, sementes por parâmetro, modo de janela em palavras ou caracteres.
"""Assinatura MinHash determinística (só biblioteca padrão) com serialização em bytes."""

import hashlib
import struct
from dataclasses import dataclass
from functools import lru_cache

from claw_precedentes.comum.texto.shingles import shingles_caracteres, shingles_tokens

#: Primo de Mersenne maior que 2**32, para as permutações do MinHash.
_PRIMO = (1 << 61) - 1
_MASCARA = (1 << 32) - 1
_MODOS = ("tokens", "caracteres")
_FORMATO_CABECALHO = ">BHIQ"
_TAMANHO_CABECALHO = struct.calcsize(_FORMATO_CABECALHO)


@dataclass(frozen=True)
class Assinatura:
    """Valores MinHash e os parâmetros que os produziram; só se comparam com parâmetros iguais."""

    valores: tuple[int, ...]
    k: int
    n_hashes: int
    semente: int
    modo: str

    def __post_init__(self) -> None:
        """Valida modo e tamanho."""
        if self.modo not in _MODOS:
            raise ValueError(f"modo inválido: {self.modo!r}")
        if len(self.valores) != self.n_hashes:
            raise ValueError("n_hashes diferente do número de valores")


@lru_cache(maxsize=16)
def _coeficientes(n_hashes: int, semente: int) -> tuple[tuple[int, int], ...]:
    """Coeficientes (a, b) de `h -> (a*h + b) mod p`, derivados da semente."""
    coeficientes = []
    for indice in range(n_hashes):
        bruto = hashlib.blake2b(f"jc:minhash:{semente}:{indice}".encode(), digest_size=16).digest()
        a = int.from_bytes(bruto[:8], "big") % (_PRIMO - 1) + 1
        b = int.from_bytes(bruto[8:], "big") % _PRIMO
        coeficientes.append((a, b))
    return tuple(coeficientes)


def assinar(
    texto: str,
    n_hashes: int = 128,
    k: int = 5,
    semente: int = 20261021,
    modo: str = "tokens",
) -> Assinatura:
    """Assina o texto: janelas de `k` palavras ou caracteres, `n_hashes` permutações."""
    if modo not in _MODOS:
        raise ValueError(f"modo inválido: {modo!r}")
    if n_hashes < 1:
        raise ValueError("n_hashes deve ser >= 1")
    janelas = shingles_tokens(texto, k) if modo == "tokens" else shingles_caracteres(texto, k)
    base = [
        int.from_bytes(hashlib.blake2b(j.encode("utf-8"), digest_size=8).digest(), "big")
        for j in janelas
    ]
    if not base:
        valores = (_MASCARA,) * n_hashes
    else:
        valores = tuple(
            min(((a * h + b) % _PRIMO) & _MASCARA for h in base)
            for a, b in _coeficientes(n_hashes, semente)
        )
    return Assinatura(valores=valores, k=k, n_hashes=n_hashes, semente=semente, modo=modo)


def _parametros(a: Assinatura) -> tuple[int, int, int, str]:
    return (a.k, a.n_hashes, a.semente, a.modo)


def similaridade(a: Assinatura, b: Assinatura) -> float:
    """Estimativa de Jaccard pela fração de posições iguais; levanta se os parâmetros diferem."""
    if _parametros(a) != _parametros(b):
        raise ValueError("assinaturas com parâmetros diferentes não são comparáveis")
    iguais = sum(1 for x, y in zip(a.valores, b.valores, strict=True) if x == y)
    return iguais / a.n_hashes


def serializar(a: Assinatura) -> bytes:
    """Formato compacto para BLOB: cabeçalho (modo, k, n_hashes, semente) e valores de 32 bits."""
    cabecalho = struct.pack(_FORMATO_CABECALHO, _MODOS.index(a.modo), a.k, a.n_hashes, a.semente)
    return cabecalho + struct.pack(f">{a.n_hashes}I", *a.valores)


def desserializar(b: bytes) -> Assinatura:
    """Inverso de `serializar`; levanta ValueError se os bytes não têm o formato."""
    if len(b) < _TAMANHO_CABECALHO:
        raise ValueError("bytes curtos demais para uma assinatura")
    codigo, k, n_hashes, semente = struct.unpack(_FORMATO_CABECALHO, b[:_TAMANHO_CABECALHO])
    if codigo >= len(_MODOS):
        raise ValueError("código de modo desconhecido")
    if len(b) != _TAMANHO_CABECALHO + 4 * n_hashes:
        raise ValueError("tamanho dos bytes incompatível com n_hashes")
    valores = struct.unpack(f">{n_hashes}I", b[_TAMANHO_CABECALHO:])
    return Assinatura(
        valores=tuple(valores), k=k, n_hashes=n_hashes, semente=semente, modo=_MODOS[codigo]
    )
