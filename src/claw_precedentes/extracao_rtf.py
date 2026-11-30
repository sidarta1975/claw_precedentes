"""Texto de RTF pela regra ``rtf_v1``, sem dependência externa.

``rtf_v1``:

- ``\\par`` e ``\\sect`` viram ``\\n``; ``\\line`` vira ``\\n``; ``\\tab`` vira ``\\t``;
  ``\\cell`` vira ``\\t`` e ``\\row`` vira ``\\n``; ``\\page`` e ``\\column`` não geram texto;
- ``\\'hh`` é lido na página de código declarada (``\\ansicpgN``, padrão 1252);
- ``\\uN`` é o caractere Unicode N, e os ``\\ucN`` caracteres seguintes (substitutos) são
  descartados;
- ``\\~`` é espaço inseparável (U+00A0), ``\\_`` é hífen inseparável (U+2011), ``\\-``
  (hífen opcional) não gera texto; ``\\emdash``, ``\\endash``, aspas e ``\\bullet`` viram o
  caractere correspondente;
- grupos ignorados: ``\\*`` (destinos opcionais), tabelas de fonte, cor e estilo, ``info``,
  imagens, cabeçalhos e rodapés de página, notas de rodapé, instruções de campo
  (``\\fldinst``; o resultado ``\\fldrslt`` fica) e texto oculto (``\\v``).

Nenhuma outra alteração: o texto sai como o documento o publica.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

METODO_RTF = "rtf_v1"

_PADRAO_RTF = re.compile(
    rb"\\([a-zA-Z]{1,32})(-?\d{1,10})? ?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|([\r\n]+)|([^\\{}\r\n]+)",
    re.S,
)
_DESTINOS_IGNORADOS = frozenset(
    {
        "fonttbl",
        "colortbl",
        "stylesheet",
        "info",
        "pict",
        "nonshppict",
        "header",
        "headerl",
        "headerr",
        "headerf",
        "footer",
        "footerl",
        "footerr",
        "footerf",
        "footnote",
        "fldinst",
        "listtable",
        "listoverridetable",
        "revtbl",
        "rsidtbl",
        "xmlnstbl",
        "themedata",
        "colorschememapping",
        "latentstyles",
        "datastore",
        "object",
        "objdata",
        "sp",
        "sn",
        "sv",
        "do",
        "pgptbl",
        "generator",
        "filetbl",
        "mmathPr",
    }
)
_PALAVRAS_TEXTO = {
    "par": "\n",
    "sect": "\n",
    "line": "\n",
    "tab": "\t",
    "cell": "\t",
    "row": "\n",
    "emdash": "\u2014",
    "endash": "\u2013",
    "lquote": "\u2018",
    "rquote": "\u2019",
    "ldblquote": "\u201c",
    "rdblquote": "\u201d",
    "bullet": "\u2022",
}
_SIMBOLOS = {"~": "\xa0", "_": "\u2011", "-": "", "\\": "\\", "{": "{", "}": "}"}


class RtfInvalido(ValueError):
    """O conteúdo não é RTF ou os grupos não fecham."""


@dataclass(frozen=True)
class _Estado:
    ignorar: bool = False
    oculto: bool = False
    uc: int = 1


def texto_rtf_v1(conteudo: bytes) -> str:
    """Texto do documento RTF pela regra ``rtf_v1``."""
    if not conteudo.lstrip().startswith(b"{\\rtf"):
        raise RtfInvalido("conteúdo não começa com {\\rtf")
    codificacao = "cp1252"
    achado = re.search(rb"\\ansicpg(\d+)", conteudo[:4096])
    if achado is not None:
        codificacao = f"cp{achado.group(1).decode()}"
    partes: list[str] = []
    bytes_pendentes = bytearray()
    pilha: list[_Estado] = []
    estado = _Estado()
    pular = 0  # caracteres substitutos de \uN ainda a descartar
    inicio_de_grupo = False
    destino_opcional = False

    def descarregar() -> None:
        if bytes_pendentes:
            partes.append(bytes_pendentes.decode(codificacao, errors="replace"))
            bytes_pendentes.clear()

    def emitir(texto: str) -> None:
        if not estado.ignorar and not estado.oculto:
            descarregar()
            partes.append(texto)

    for item in _PADRAO_RTF.finditer(conteudo):
        palavra, parametro, hexa, simbolo, chave, quebra, texto = item.groups()
        if quebra is not None:
            continue
        if chave == b"{":
            descarregar()
            pilha.append(estado)
            inicio_de_grupo = True
            destino_opcional = False
            pular = 0
            continue
        if chave == b"}":
            descarregar()
            if not pilha:
                raise RtfInvalido("grupo fechado sem ter sido aberto")
            estado = pilha.pop()
            inicio_de_grupo = False
            pular = 0
            continue
        primeiro = inicio_de_grupo
        inicio_de_grupo = False
        if simbolo is not None:
            s = simbolo.decode("latin-1")
            if s == "*" and primeiro:
                destino_opcional = True
                inicio_de_grupo = True  # a palavra seguinte ainda é o começo do destino
                continue
            if pular:
                pular -= 1
                continue
            if s in _SIMBOLOS:
                emitir(_SIMBOLOS[s])
            continue
        if hexa is not None:
            if pular:
                pular -= 1
                continue
            if not estado.ignorar and not estado.oculto:
                bytes_pendentes.extend(bytes.fromhex(hexa.decode()))
            continue
        if palavra is not None:
            nome = palavra.decode("ascii")
            if (primeiro and destino_opcional) or nome in _DESTINOS_IGNORADOS:
                estado = replace(estado, ignorar=True)
                destino_opcional = False
                continue
            destino_opcional = False
            if nome == "u" and parametro is not None:
                valor = int(parametro)
                emitir(chr(valor + 65536 if valor < 0 else valor))
                pular = estado.uc
            elif nome == "uc" and parametro is not None:
                estado = replace(estado, uc=int(parametro))
            elif nome == "v":
                estado = replace(estado, oculto=parametro != b"0")
            elif nome == "bin" and parametro is not None:
                raise RtfInvalido("\\bin não suportado por rtf_v1")
            elif nome in _PALAVRAS_TEXTO:
                pular = 0
                emitir(_PALAVRAS_TEXTO[nome])
            continue
        if texto is not None:
            if pular:
                consumidos = min(pular, len(texto))
                pular -= consumidos
                texto = texto[consumidos:]
                if not texto:
                    continue
            if not estado.ignorar and not estado.oculto:
                bytes_pendentes.extend(texto)
    descarregar()
    if pilha:
        raise RtfInvalido(f"{len(pilha)} grupo(s) sem fechar")
    return "".join(partes)
