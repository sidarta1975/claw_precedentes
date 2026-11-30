import unicodedata

from claw_precedentes.padronizacao import impressao, padronizar, sha256_bytes


def test_casos_do_pandora() -> None:
    assert padronizar("") == ""
    assert padronizar("﻿Texto com BOM") == "Texto com BOM"
    nfd = unicodedata.normalize("NFD", "ação")
    assert padronizar(nfd) == unicodedata.normalize("NFC", "ação")
    assert padronizar("linha1\r\nlinha2\rlinha3") == "linha1\nlinha2\nlinha3"
    assert padronizar("  texto  ") == "texto"
    assert padronizar("\n\ntexto\n\n") == "texto"
    assert padronizar("texto\x01com\x0bcontrole") == "textocomcontrole"
    assert "\t" in padronizar("texto\tcom\nnovas\rlinhas")


def test_pipeline_completo() -> None:
    bruto = "﻿" + unicodedata.normalize("NFD", "ção") + "\r\n" + "texto\x0b" + "  "
    assert padronizar(bruto) == unicodedata.normalize("NFC", "ção") + "\ntexto"


def test_impressao() -> None:
    assert impressao("abc") == (
        "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )
    assert sha256_bytes(b"abc") == impressao("abc")
