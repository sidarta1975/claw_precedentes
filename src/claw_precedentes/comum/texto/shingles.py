# copiado de jurimetria_comum/texto/shingles.py v0.2 em 2026-11-28 para claw_precedentes — não editar sem registrar divergência no CHANGELOG do projeto
# jurimetria_comum/texto/shingles.py — v0.2
"""Janelas deslizantes de palavras e de caracteres, e a similaridade de Jaccard exata."""

from claw_precedentes.comum.texto.normalizacao import normalizar, tokens


def shingles_tokens(texto: str, k: int = 5) -> set[str]:
    """Janelas de `k` palavras do texto normalizado; texto curto vira uma janela só."""
    if k < 1:
        raise ValueError("k deve ser >= 1")
    palavras = tokens(texto)
    if len(palavras) < k:
        return {" ".join(palavras)} if palavras else set()
    return {" ".join(palavras[i : i + k]) for i in range(len(palavras) - k + 1)}


def shingles_caracteres(texto: str, k: int = 9) -> set[str]:
    """Janelas de `k` caracteres do texto normalizado; texto curto vira uma janela só."""
    if k < 1:
        raise ValueError("k deve ser >= 1")
    base = normalizar(texto)
    if len(base) < k:
        return {base} if base else set()
    return {base[i : i + k] for i in range(len(base) - k + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    """Jaccard exato; dois conjuntos vazios contam como idênticos (1.0)."""
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)
