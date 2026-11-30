"""Padronização do texto e impressão digital, idênticas às do pandora_96.

Reproduz ``normalize_text`` e ``compute_main_text_hash`` de
``pandora_96/pandora/modules/module_01_ingestion/service.py`` (ADR-T-023/024):
BOM → NFC → quebras de linha → caracteres de controle → espaços nas pontas.
O texto original nunca é alterado; o padronizado serve só para comparar.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata

_CONTROLE = re.compile(r"[\x00-\x08\x0B-\x0C\x0E-\x1F]")


def padronizar(texto: str) -> str:
    """Texto padronizado para comparação (não é o texto gravado)."""
    resultado = texto.lstrip("﻿")
    resultado = unicodedata.normalize("NFC", resultado)
    resultado = resultado.replace("\r\n", "\n").replace("\r", "\n")
    resultado = _CONTROLE.sub("", resultado)
    return resultado.strip()


def impressao(texto_padronizado: str) -> str:
    """Impressão digital ``sha256:<hex>`` do texto já padronizado."""
    return "sha256:" + hashlib.sha256(texto_padronizado.encode("utf-8")).hexdigest()


def sha256_bytes(conteudo: bytes) -> str:
    """Impressão digital ``sha256:<hex>`` de bytes brutos."""
    return "sha256:" + hashlib.sha256(conteudo).hexdigest()
