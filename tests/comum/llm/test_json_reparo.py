from claw_precedentes.comum.llm.json_reparo import carregar, extrair_json, reparar


def test_extrair_ignora_cerca_e_prosa() -> None:
    resposta = 'Claro! Segue:\n```json\n{"a": {"b": "}"}, "c": [1, 2]}\n```\nEspero ter ajudado.'
    assert extrair_json(resposta) == '{"a": {"b": "}"}, "c": [1, 2]}'
    assert extrair_json("sem json") is None
    assert extrair_json('{"a": 1') is None


def test_carregar_cerca_de_codigo() -> None:
    assert carregar('```json\n{"a": 1}\n```') == {"a": 1}


def test_carregar_virgula_final() -> None:
    assert carregar('{"a": [1, 2,], "b": "x",}') == {"a": [1, 2], "b": "x"}


def test_carregar_prosa_antes_do_json() -> None:
    assert carregar('Aqui está o resultado: {"a": "valor"} fim') == {"a": "valor"}


def test_carregar_aspas_simples_e_chaves_abertas() -> None:
    assert carregar("{'a': 'it\\'s', 'b': {'c': \"x\"") == {"a": "it's", "b": {"c": "x"}}


def test_reparar_conservador_nao_inventa_texto() -> None:
    assert reparar('{"a": "texto cortado') == '{"a": "texto cortado'
    assert carregar('{"a": "texto cortado') is None
    assert reparar('{"a": ",}"}') == '{"a": ",}"}'


def test_carregar_rejeita_o_que_nao_e_objeto() -> None:
    assert carregar("[1, 2]") is None
    assert carregar("") is None
