import csv
import json
from pathlib import Path

import pytest

from claw_precedentes import vocabulario as v

FIXTURE = Path(__file__).parents[1] / "fixtures" / "metadados_all_amostra.csv"


def test_todos_carregam() -> None:
    for nome in v.NOMES:
        voc = v.carregar(nome)
        assert voc.versao
        assert voc.origem


def test_valores_iguais_a_amostra_do_pandora() -> None:
    with FIXTURE.open(encoding="utf-8") as f:
        linhas = {r["Classification"]: r["Allowed_Values"].split(";") for r in csv.DictReader(f)}
    for campo, esperados in linhas.items():
        voc = v.carregar(campo)
        disponiveis = [x.codigo for x in voc.valores if x.disponivel_no_pandora]
        assert disponiveis == esperados


def test_valor_fora_do_vocabulario() -> None:
    with pytest.raises(v.ValorForaDoVocabulario):
        v.carregar("court_name").exigir("TJXX")
    with pytest.raises(v.ValorForaDoVocabulario):
        v.carregar("nao_existe")


def test_vinculantes_vazio() -> None:
    assert v.carregar("vinculantes").valores == ()


@pytest.mark.parametrize(
    ("tribunal", "familia"),
    [
        ("STJ", "STJ"),
        ("TRF6", "TRF"),
        ("TRT02", "TRT"),
        ("TRE-SP", "TRE"),
        ("TJMG", "TJ"),
        ("TJMS", "TJ"),
        ("TJMMG", "TJM"),
        ("TNU", "TNU"),
        ("TRU3", "TRU"),
        ("TJDFT", "TJ"),
    ],
)
def test_familia(tribunal: str, familia: str) -> None:
    assert v.familia_do_tribunal(tribunal) == familia


def test_todo_tribunal_tem_familia() -> None:
    for codigo in v.carregar("court_name").codigos():
        v.familia_do_tribunal(codigo)


def test_conversao_coerente_com_vocabularios() -> None:
    tabela = json.loads((v.PASTA / "conversao_especie.json").read_text(encoding="utf-8"))
    tipos = v.carregar("legal_case_type")
    hierarquia = v.carregar("precedent_hierarchy")
    for e in tabela["entradas"]:
        c = v.converter_especie(e["especie"], e["familia"])
        assert c.familia in tabela["familias"]
        if c.legal_case_type is not None:
            tipos.exigir(c.legal_case_type)
        if c.precedent_hierarchy is not None:
            hierarquia.exigir(c.precedent_hierarchy)
        if c.legal_case_type is None or c.precedent_hierarchy is None:
            assert c.motivo


def test_conversoes_conhecidas() -> None:
    c = v.converter_especie("TEMA_REPETITIVO", "STJ")
    assert (c.legal_case_type, c.precedent_hierarchy) == (
        "recurso_repetitivo",
        "4_Recurso_Repetitivo_STJ",
    )
    assert v.converter_especie("RESP_RELEVANCIA", "STJ").precedent_hierarchy is None
    with pytest.raises(v.ValorForaDoVocabulario):
        v.converter_especie("TEMA_RG", "STJ")
    with pytest.raises(v.ValorForaDoVocabulario):
        v.converter_especie("INEXISTENTE", "STJ")


def test_situacao_sem_tabela() -> None:
    assert v.converter_situacao("STJ", "qualquer") is None
    with pytest.raises(v.ValorForaDoVocabulario):
        v.converter_situacao("TST", "x")


def test_situacao_stj() -> None:
    tabela = json.loads((v.PASTA / "conversao_situacao.json").read_text(encoding="utf-8"))
    stj = tabela["familias"]["STJ"]
    status = v.carregar("precedent_status")
    assert len(stj) == 30  # 26 do Temas.csv + 4 do PDF de súmulas
    for literal, valor in stj.items():
        if valor is not None:
            assert status.contem(valor), literal
            assert v.converter_situacao("STJ", literal) == valor
    assert v.converter_situacao("STJ", "Cancelada") == "cancelado"
    assert v.converter_situacao("STJ", "Cancelado") == "cancelado"
    assert "Vinculada a Tema" in stj
    assert v.converter_situacao("STJ", "Vinculada a Tema") is None
