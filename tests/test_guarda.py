"""Garante que dado real, caminho de máquina ou segredo não entram no repositório."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
IGNORADAS = {"dados", ".git", ".venv", ".mypy_cache", ".pytest_cache", ".ruff_cache", "__pycache__"}
EXTENSOES_DADO = {".db", ".sqlite", ".xlsx", ".csv"}
CAMINHO_MAQUINA = re.compile(r"/Users/|/home/")
SEGREDO = re.compile(r"client_secret|token\s*=|password", re.IGNORECASE)
ESTE_ARQUIVO = Path(__file__).resolve()


def _arquivos() -> list[Path]:
    saida = []
    for caminho in RAIZ.rglob("*"):
        partes = set(caminho.relative_to(RAIZ).parts)
        if caminho.is_file() and not partes & IGNORADAS:
            saida.append(caminho)
    return saida


def test_sem_arquivo_de_dado_fora_das_fixtures() -> None:
    fixtures = RAIZ / "tests" / "fixtures"
    proibidos = [
        str(c.relative_to(RAIZ))
        for c in _arquivos()
        if c.suffix.lower() in EXTENSOES_DADO and fixtures not in c.parents
    ]
    assert proibidos == []


def test_sem_caminho_de_maquina_nem_segredo() -> None:
    achados = []
    for caminho in _arquivos():
        if caminho.suffix == ".md" or caminho.resolve() == ESTE_ARQUIVO:
            continue
        try:
            texto = caminho.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if CAMINHO_MAQUINA.search(texto) or SEGREDO.search(texto):
            achados.append(str(caminho.relative_to(RAIZ)))
    assert achados == []
