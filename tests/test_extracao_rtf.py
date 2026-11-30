import pytest

from claw_precedentes.extracao_rtf import RtfInvalido, texto_rtf_v1


def _rtf(corpo: str) -> bytes:
    return ("{\\rtf1\\ansi\\ansicpg1252\\uc1 " + corpo + "}").encode("ascii")


def test_paragrafos_tabulacao_e_quebra_suave() -> None:
    assert texto_rtf_v1(_rtf("a\\tab b\\par c\\line d\\par")) == "a\tb\nc\nd\n"


def test_hexa_na_pagina_de_codigo_e_unicode_com_substituto() -> None:
    assert texto_rtf_v1(_rtf("S\\'famula \\u8722\\'2d1 h\\u237?fen")) == "Súmula −1 hífen"


def test_simbolos_e_aspas() -> None:
    texto = texto_rtf_v1(_rtf("a\\~b\\_c\\-d \\ldblquote x\\rdblquote  \\endash  \\{\\}\\\\"))
    assert texto == "a\xa0b‑cd “x” – {}\\"


def test_grupos_ignorados_e_resultado_de_campo() -> None:
    corpo = (
        "{\\fonttbl{\\f0 Times;}}{\\colortbl;\\red0;}{\\*\\generator X;}{\\info{\\title T}}"
        "{\\header cab\\par}{\\footer rod\\par}{\\pict 0a0b}"
        "{\\field{\\*\\fldinst HYPERLINK x}{\\fldrslt vis\\'edvel}}"
        "{\\v oculto}{\\v0 aparece}"
    )
    assert texto_rtf_v1(_rtf(corpo)) == "visívelaparece"


def test_espaco_depois_da_palavra_de_controle_e_consumido() -> None:
    assert texto_rtf_v1(_rtf("\\b negrito\\b0  depois")) == "negrito depois"


def test_quebras_de_linha_do_arquivo_nao_sao_texto() -> None:
    assert texto_rtf_v1(_rtf("um\r\ndois\\par")) == "umdois\n"


def test_rtf_invalido() -> None:
    with pytest.raises(RtfInvalido):
        texto_rtf_v1(b"<html>")
    with pytest.raises(RtfInvalido):
        texto_rtf_v1(b"{\\rtf1 {aberto}")
