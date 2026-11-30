import pytest

from claw_precedentes.comum.texto.normalizacao import normalizar, normalizar_nome, tokens
from claw_precedentes.comum.texto.shingles import jaccard, shingles_caracteres, shingles_tokens


def test_normalizar_basico() -> None:
    assert normalizar("  Ação,  CÔNEGO!\n\tÀ-toa  ") == "acao conego a toa"


def test_normalizar_numeros_viram_marcador() -> None:
    assert normalizar("Valor de R$ 1.234,56 em 12/03/2020.") == "valor de r # em #"
    assert normalizar("Valor 10", remover_numeros=False) == "valor 10"


def test_normalizar_nomes_proprios() -> None:
    texto = "Hoje Maria Souza falou. Depois José chegou com Ana."
    assert normalizar(texto, remover_nomes_proprios=True) == "hoje @ falou depois @ chegou com @"
    assert normalizar(texto) == "hoje maria souza falou depois jose chegou com ana"


def test_normalizar_vazio() -> None:
    assert normalizar("") == ""
    assert normalizar("   ...  ") == ""


def test_tokens() -> None:
    assert tokens("Um dois, TRÊS 4") == ["um", "dois", "tres", "#"]
    assert tokens("") == []


def test_shingles_tokens() -> None:
    assert shingles_tokens("a b c d", k=2) == {"a b", "b c", "c d"}
    assert shingles_tokens("a b", k=5) == {"a b"}
    assert shingles_tokens("", k=2) == set()
    with pytest.raises(ValueError):
        shingles_tokens("a", k=0)


def test_shingles_caracteres() -> None:
    assert shingles_caracteres("abcd", k=3) == {"abc", "bcd"}
    assert shingles_caracteres("ab", k=9) == {"ab"}
    assert shingles_caracteres("", k=3) == set()
    with pytest.raises(ValueError):
        shingles_caracteres("a", k=0)


def test_jaccard() -> None:
    assert jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert jaccard(set(), set()) == 1.0
    assert jaccard({"a"}, set()) == 0.0


def test_normalizar_nome_pessoa_colapsa_variantes() -> None:
    chave = normalizar_nome("Des. Federal MARIA DE SOUZA E SILVA")
    assert chave == "maria souza silva"
    assert normalizar_nome("Juíza Federal Substituta Maria de Souza e Silva") == chave
    assert normalizar_nome("maria souza silva, relatora") == chave
    assert normalizar_nome("João Pedro Alves") != chave


def test_normalizar_nome_ente_colapsa_sufixos() -> None:
    chave = normalizar_nome("CAIXA ECONÔMICA FEDERAL", pessoa=False)
    assert chave == "caixa economica federal"
    com_sigla = normalizar_nome("Caixa Economica Federal - CEF", pessoa=False)
    assert com_sigla == "caixa economica federal cef"
    assert normalizar_nome("Banco Exemplo S.A.", pessoa=False) == "banco exemplo"
    assert normalizar_nome("Banco Exemplo S/A", pessoa=False) == "banco exemplo"
    assert normalizar_nome("Banco Exemplo LTDA.", pessoa=False) == "banco exemplo"
    assert normalizar_nome("Banco Exemplo SA", pessoa=False) == "banco exemplo"
    assert normalizar_nome("Banco Exemplo S. A.", pessoa=False) == "banco exemplo"
    assert normalizar_nome("Banco Exemplo Ltda", pessoa=False) == "banco exemplo"


def test_normalizar_nome_nao_funde_barra_dentro_de_palavra() -> None:
    assert normalizar_nome("Dias/Alves Comércio", pessoa=False) == "dias alves comercio"


def test_normalizar_nome_vazio_e_numeros() -> None:
    assert normalizar_nome("Dr.") == ""
    assert normalizar_nome("OAB/SP 123.456", pessoa=False) == "oab sp 123 456"
