from pathlib import Path

import pytest

from claw_precedentes.config import ConfigInvalida, carregar_config, validar


def test_exemplo_carrega() -> None:
    config = carregar_config()
    assert config.contato_robo
    assert config.intervalo_min_s <= config.intervalo_max_s
    assert config.pasta_dados.name == "dados"


def test_pasta_relativa_vira_absoluta(tmp_path: Path) -> None:
    config = validar({"contato_robo": "x@y.invalid"}, tmp_path)
    assert config.pasta_dados == tmp_path / "dados"
    assert config.tentativas == 3


@pytest.mark.parametrize(
    "dados",
    [
        {},
        {"contato_robo": "  "},
        {"contato_robo": "x", "intervalo_min_s": 6, "intervalo_max_s": 5},
        {"contato_robo": "x", "tentativas": 0},
        {"contato_robo": "x", "nivel_log": "VERBOSO"},
        {"contato_robo": "x", "intervalo_min_s": -1},
    ],
)
def test_valores_invalidos(dados: dict[str, object]) -> None:
    with pytest.raises(ConfigInvalida):
        validar(dados)
