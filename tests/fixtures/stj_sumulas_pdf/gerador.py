"""Gera PDF sintético com a diagramação do PDF de súmulas do STJ (textos inventados).

Fonte Helvetica com ``/ToUnicode`` (um byte por caractere), uma linha por ``Tj``.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

PAGINAS_JSON = Path(__file__).with_name("paginas.json")


def carregar_paginas() -> list[list[str]]:
    """Linhas de cada página do PDF sintético."""
    dados: list[list[str]] = json.loads(PAGINAS_JSON.read_text(encoding="utf-8"))
    return dados


def gerar_pdf(paginas: list[list[str]]) -> bytes:
    """PDF com uma página por item de ``paginas`` e uma linha de texto por string."""
    caracteres = sorted({c for pagina in paginas for linha in pagina for c in linha})
    if len(caracteres) > 200:
        raise ValueError("caracteres demais para fonte de um byte")
    codigo = {c: 32 + i for i, c in enumerate(caracteres)}
    cmap = (
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /X def\n"
        "1 begincodespacerange <00> <FF> endcodespacerange\n"
        f"{len(caracteres)} beginbfchar\n"
        + "".join(f"<{codigo[c]:02X}> <{ord(c):04X}>\n" for c in caracteres)
        + "endbfchar endcmap CMapName currentdict /CMap defineresource pop end end"
    )
    objetos: list[bytes] = []

    def novo(conteudo: bytes = b"") -> int:
        objetos.append(conteudo)
        return len(objetos)

    def fluxo(texto: str) -> bytes:
        dados = texto.encode("latin-1")
        return b"<< /Length %d >>\nstream\n" % len(dados) + dados + b"\nendstream"

    id_cmap = novo(fluxo(cmap))
    id_fonte = novo(
        (
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /FirstChar 0 /LastChar 255"
            f" /ToUnicode {id_cmap} 0 R >>"
        ).encode()
    )
    id_paginas = novo()
    filhas: list[int] = []
    for linhas in paginas:
        conteudo = "BT /F1 10 Tf 50 800 Td 12 TL\n"
        for linha in linhas:
            conteudo += "<" + "".join(f"{codigo[c]:02X}" for c in linha) + "> Tj T*\n"
        conteudo += "ET"
        id_conteudo = novo(fluxo(conteudo))
        filhas.append(
            novo(
                (
                    f"<< /Type /Page /Parent {id_paginas} 0 R /MediaBox [0 0 595 842]"
                    f" /Contents {id_conteudo} 0 R"
                    f" /Resources << /Font << /F1 {id_fonte} 0 R >> >> >>"
                ).encode()
            )
        )
    objetos[id_paginas - 1] = (
        f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in filhas)}] /Count {len(filhas)} >>"
    ).encode()
    id_catalogo = novo(f"<< /Type /Catalog /Pages {id_paginas} 0 R >>".encode())
    saida = io.BytesIO()
    saida.write(b"%PDF-1.4\n")
    posicoes: list[int] = []
    for numero, objeto in enumerate(objetos, start=1):
        posicoes.append(saida.tell())
        saida.write(f"{numero} 0 obj\n".encode() + objeto + b"\nendobj\n")
    inicio_xref = saida.tell()
    saida.write(f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode())
    saida.write("".join(f"{p:010d} 00000 n \n" for p in posicoes).encode())
    saida.write(
        f"trailer << /Size {len(objetos) + 1} /Root {id_catalogo} 0 R >>\n"
        f"startxref\n{inicio_xref}\n%%EOF\n".encode()
    )
    return saida.getvalue()
