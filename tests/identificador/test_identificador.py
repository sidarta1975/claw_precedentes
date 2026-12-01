from datetime import date

import pytest

from claw_precedentes.identificador import (
    IdentificadorInvalido,
    PartesIdentificador,
    formar,
    formar_sem_numero,
    ler,
    normalizar_numero,
)
from claw_precedentes.vocabulario import carregar

HASH = "sha256:" + "ab12cd34" + "0" * 56


@pytest.mark.parametrize(
    ("args", "esperado"),
    [
        (("STJ", "SUMULA", "479"), "STJ:SUMULA:479"),
        (("STF", "TEMA_RG", "1.234"), "STF:TEMA_RG:1234"),
        (("TRU4", "SUMULA", "12"), "TRU4:SUMULA:12"),
        (("TRE-SP", "SUMULA", "3"), "TRE-SP:SUMULA:3"),
    ],
)
def test_exemplos(args: tuple[str, str, str], esperado: str) -> None:
    assert formar(*args) == esperado


def test_oj_com_orgao() -> None:
    assert formar("TST", "OJ", "1", orgao="SDI-1") == "TST:OJ:SDI1:1"
    assert formar("TST", "OJ", "1", orgao="SDI1") != formar("TST", "OJ", "1", orgao="SDI-2")


def test_enunciado_numera_por_orgao_desde_a_versao_1_1() -> None:
    assert formar("TNU", "ENUNCIADO", "1", orgao="QO") == "TNU:ENUNCIADO:QO:1"
    assert formar("TJSP", "ENUNCIADO", "1", orgao="Turma Unif") != formar(
        "TJSP", "ENUNCIADO", "1", orgao="Colégio Cível"
    )
    assert ler("TNU:ENUNCIADO:QO:1") == PartesIdentificador("TNU", "ENUNCIADO", "QO", "1", False)
    with pytest.raises(IdentificadorInvalido):
        formar("TNU", "ENUNCIADO", "1")


def test_adi_e_adpf_diferentes() -> None:
    assert formar("STF", "ADI", "1234") != formar("STF", "ADPF", "1234")


@pytest.mark.parametrize("texto", ["1.234", "01234", "1234", " 1234 "])
def test_numero_normalizado(texto: str) -> None:
    assert formar("STF", "TEMA_RG", texto) == "STF:TEMA_RG:1234"


def test_sufixo_letra() -> None:
    assert normalizar_numero("12-A") == "12A"
    assert normalizar_numero("0") == "0"


@pytest.mark.parametrize("texto", ["", "abc", "12AB", "1/2"])
def test_numero_invalido(texto: str) -> None:
    with pytest.raises(IdentificadorInvalido):
        normalizar_numero(texto)


def test_ida_e_volta_todas_especies() -> None:
    for valor in carregar("especie").valores:
        orgao = "SDI1" if valor.codigo in ("OJ", "ENUNCIADO") else None
        ext = formar("STJ", valor.codigo, "7", orgao=orgao)
        assert ler(ext) == PartesIdentificador("STJ", valor.codigo, orgao, "7", False)
        ext_sn = formar_sem_numero("STJ", valor.codigo, date(2026, 9, 3), HASH, orgao=orgao)
        partes = ler(ext_sn)
        assert partes.sem_numero
        assert partes.numero == "SN-20260903-ab12cd34"


def test_orgao_obrigatorio_e_proibido() -> None:
    with pytest.raises(IdentificadorInvalido) as erro:
        formar("TST", "OJ", "1")
    assert erro.value.parte == "orgao"
    with pytest.raises(IdentificadorInvalido):
        formar("STJ", "SUMULA", "1", orgao="CE")


def test_vocabulario() -> None:
    with pytest.raises(IdentificadorInvalido) as erro:
        formar("TJXX", "SUMULA", "1")
    assert erro.value.parte == "tribunal"
    with pytest.raises(IdentificadorInvalido) as erro:
        formar("STJ", "INVENTADA", "1")
    assert erro.value.parte == "especie"


@pytest.mark.parametrize(
    "texto",
    [
        "STJ:SUMULA",
        "STJ:SUMULA:01",
        "STJ:SUMULA:X:1",
        "TST:OJ:SDI-1:1",
        "STJ:SUMULA:SN-20261340-ab12cd34",
        "STJ:SUMULA:1:2:3",
    ],
)
def test_ler_invalido(texto: str) -> None:
    with pytest.raises(IdentificadorInvalido):
        ler(texto)


def test_hash_invalido() -> None:
    with pytest.raises(IdentificadorInvalido):
        formar_sem_numero("STJ", "SUMULA", date(2026, 1, 1), "xyz")
