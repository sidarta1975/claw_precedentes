"""Configuração do logging do projeto."""

from __future__ import annotations

import logging

from claw_precedentes.config import Config

FORMATO = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configurar_log(config: Config) -> None:
    """Grava o log em dados/logs/claw_precedentes.log e na tela."""
    pasta = config.pasta_dados / "logs"
    pasta.mkdir(parents=True, exist_ok=True)
    raiz = logging.getLogger()
    raiz.setLevel(config.nivel_log)
    for handler in list(raiz.handlers):
        raiz.removeHandler(handler)
    formato = logging.Formatter(FORMATO)
    arquivo = logging.FileHandler(pasta / "claw_precedentes.log", encoding="utf-8")
    arquivo.setFormatter(formato)
    tela = logging.StreamHandler()
    tela.setFormatter(formato)
    raiz.addHandler(arquivo)
    raiz.addHandler(tela)
