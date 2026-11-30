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


def test_intervalo_por_dominio_do_exemplo() -> None:
    import tomllib

    raiz = Path(__file__).parents[1]
    with (raiz / "config" / "config_exemplo.toml").open("rb") as f:
        config = validar(tomllib.load(f), raiz)
    assert config.intervalo_de("www.tst.jus.br") == (10.0, 15.0)
    assert config.intervalo_de("portal.stf.jus.br") == (2.0, 5.0)


@pytest.mark.parametrize(
    "tabela",
    [
        "não é tabela",
        {"x.invalid": {"intervalo_min_s": 5}},
        {"x.invalid": {"intervalo_min_s": 9, "intervalo_max_s": 5}},
        {"x.invalid": {"intervalo_min_s": -1, "intervalo_max_s": 5}},
    ],
)
def test_intervalo_por_dominio_invalido(tabela: object) -> None:
    with pytest.raises(ConfigInvalida):
        validar({"contato_robo": "x", "intervalo_por_dominio": tabela})
