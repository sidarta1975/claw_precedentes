import random

import pytest

from claw_precedentes.comum.texto.minhash import (
    Assinatura,
    assinar,
    desserializar,
    serializar,
    similaridade,
)
from claw_precedentes.comum.texto.shingles import jaccard, shingles_caracteres, shingles_tokens

VOCABULARIO = [f"p{i}" for i in range(400)]


def _par_aleatorio(rng: random.Random) -> tuple[str, str]:
    base = [rng.choice(VOCABULARIO) for _ in range(60)]
    outra = [rng.choice(VOCABULARIO) if rng.random() < rng.random() else t for t in base]
    return " ".join(base), " ".join(outra)


def test_similaridade_proxima_do_jaccard_exato() -> None:
    rng = random.Random(7)
    for _ in range(50):
        a, b = _par_aleatorio(rng)
        exato = jaccard(shingles_tokens(a, 3), shingles_tokens(b, 3))
        estimado = similaridade(assinar(a, n_hashes=2048, k=3), assinar(b, n_hashes=2048, k=3))
        assert abs(estimado - exato) < 0.05


def test_similaridade_modo_caracteres() -> None:
    a, b = "o rato roeu a roupa do rei de roma", "o rato roeu a roupa do rei de paris"
    exato = jaccard(shingles_caracteres(a, 5), shingles_caracteres(b, 5))
    est = similaridade(
        assinar(a, 1024, 5, modo="caracteres"), assinar(b, 1024, 5, modo="caracteres")
    )
    assert abs(est - exato) < 0.06


def test_assinatura_deterministica_e_identica() -> None:
    a = assinar("um texto qualquer para assinar com cuidado e calma", k=3)
    assert a == assinar("um texto qualquer para assinar com cuidado e calma", k=3)
    assert similaridade(a, a) == 1.0


def test_semente_muda_valores() -> None:
    t = "um texto qualquer para assinar com cuidado e calma"
    assert assinar(t, k=3, semente=1).valores != assinar(t, k=3, semente=2).valores


def test_parametros_diferentes_levantam() -> None:
    t = "um texto qualquer para assinar com cuidado e calma"
    with pytest.raises(ValueError):
        similaridade(assinar(t, k=3), assinar(t, k=4))
    with pytest.raises(ValueError):
        similaridade(assinar(t, n_hashes=64, k=3), assinar(t, n_hashes=128, k=3))


def test_texto_vazio_nao_quebra() -> None:
    a = assinar("")
    assert len(a.valores) == 128
    assert similaridade(a, assinar("...")) == 1.0


def test_parametros_invalidos() -> None:
    with pytest.raises(ValueError):
        assinar("x", modo="outro")
    with pytest.raises(ValueError):
        assinar("x", n_hashes=0)
    with pytest.raises(ValueError):
        Assinatura(valores=(1, 2), k=1, n_hashes=3, semente=0, modo="tokens")
    with pytest.raises(ValueError):
        Assinatura(valores=(1,), k=1, n_hashes=1, semente=0, modo="x")


def test_serializacao_ida_e_volta() -> None:
    for modo in ("tokens", "caracteres"):
        a = assinar("texto de teste para serializar e voltar igual", 64, 4, 99, modo)
        b = serializar(a)
        assert len(b) == 15 + 4 * 64
        assert desserializar(b) == a


def test_desserializar_rejeita_lixo() -> None:
    a = serializar(assinar("texto de teste para serializar e voltar igual", 8, 3))
    with pytest.raises(ValueError):
        desserializar(b"curto")
    with pytest.raises(ValueError):
        desserializar(a[:-1])
    with pytest.raises(ValueError):
        desserializar(bytes([9]) + a[1:])
