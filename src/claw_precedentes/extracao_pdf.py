"""Extração da camada de texto de PDF com ``pypdf``, sem nenhum ajuste no texto."""

from __future__ import annotations

import io

import pypdf


class PdfSemTexto(ValueError):
    """O PDF tem página sem camada de texto (exigiria OCR)."""


def versao_pypdf() -> str:
    """Versão do ``pypdf`` usada na extração, para registro."""
    return str(pypdf.__version__)


def textos_das_paginas(conteudo: bytes, permitir_vazias: bool = False) -> list[str]:
    """Texto de cada página, na ordem, exatamente como o ``pypdf`` extrai.

    Página sem camada de texto faz parar, salvo com ``permitir_vazias`` (a fonte então
    confere que nenhuma página vazia cai no meio do conteúdo, como uma capa só de imagem).
    """
    leitor = pypdf.PdfReader(io.BytesIO(conteudo))
    textos: list[str] = []
    for numero, pagina in enumerate(leitor.pages, start=1):
        texto = pagina.extract_text() or ""
        if not texto.strip() and not permitir_vazias:
            raise PdfSemTexto(f"página {numero} sem camada de texto")
        textos.append(texto)
    if not textos:
        raise PdfSemTexto("PDF sem páginas")
    return textos
