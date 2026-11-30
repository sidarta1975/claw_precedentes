import json
from itertools import combinations
from pathlib import Path

import pytest

from claw_precedentes.comum.texto.lsh import IndiceLSH, parametros_para_limiar
from claw_precedentes.comum.texto.minhash import assinar
from claw_precedentes.comum.texto.shingles import jaccard, shingles_tokens

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
FIXTURE = FIXTURES / "texto" / "modelos_sinteticos.json"


def _docs() -> dict[str, str]:
    dados = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return {d["id"]: d["texto"] for d in dados["documentos"]}


def _indice() -> tuple[IndiceLSH, dict[str, str]]:
    textos = _docs()
    bandas, linhas = parametros_para_limiar(128, 0.8)
    indice = IndiceLSH(bandas, linhas)
    for i, t in textos.items():
        indice.adicionar(i, assinar(t))
    return indice, textos


def test_parametros_para_limiar() -> None:
    bandas, linhas = parametros_para_limiar(128, 0.8)
    assert bandas * linhas <= 128
    assert 1 - (1 - 0.8**linhas) ** bandas >= 0.95
    assert parametros_para_limiar(10, 0.0001) == (10, 1)
    with pytest.raises(ValueError):
        parametros_para_limiar(0, 0.5)
    with pytest.raises(ValueError):
        parametros_para_limiar(128, 0.0)


def test_pares_recall_total_e_poucos_falsos() -> None:
    indice, textos = _indice()
    janelas = {i: shingles_tokens(t) for i, t in textos.items()}
    verdadeiros = {
        (a, b) for a, b in combinations(sorted(textos), 2) if jaccard(janelas[a], janelas[b]) >= 0.8
    }
    assert len(verdadeiros) == 3 * 45  # 3 modelos x C(10, 2)
    encontrados = {(a, b) for a, b, _ in indice.pares(0.8)}
    assert verdadeiros <= encontrados


def test_candidatos_sem_muitos_falsos() -> None:
    indice, textos = _indice()
    janelas = {i: shingles_tokens(t) for i, t in textos.items()}
    total = falsos = 0
    for i, t in textos.items():
        for outro in indice.candidatos(assinar(t)) - {i}:
            total += 1
            falsos += jaccard(janelas[i], janelas[outro]) < 0.8
    assert total > 0
    assert falsos / total <= 0.10


def test_pares_ordenados_e_sem_duplicata() -> None:
    indice, _ = _indice()
    pares = indice.pares(0.8)
    assert len(pares) == len({(a, b) for a, b, _ in pares})
    assert all(a < b for a, b, _ in pares)
    sims = [s for _, _, s in pares]
    assert sims == sorted(sims, reverse=True)


def test_validacoes() -> None:
    with pytest.raises(ValueError):
        IndiceLSH(0, 4)
    indice = IndiceLSH(4, 4)
    indice.adicionar("a", assinar("um dois tres quatro cinco seis sete", k=3))
    with pytest.raises(ValueError):
        indice.adicionar("a", assinar("um dois tres quatro cinco seis sete", k=3))
    with pytest.raises(ValueError):
        indice.adicionar("b", assinar("um dois tres quatro cinco seis sete", k=4))
    with pytest.raises(ValueError):
        indice.adicionar("c", assinar("um dois tres", n_hashes=8, k=3))
    with pytest.raises(ValueError):
        indice.candidatos(assinar("um dois tres", n_hashes=8, k=3))
