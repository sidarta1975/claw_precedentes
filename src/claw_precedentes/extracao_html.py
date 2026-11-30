"""Texto de HTML pela regra ``html_v1`` e leitura de seções ``div.titulo`` + ``div.parCOM``.

``html_v1``: etiquetas removidas, entidades decodificadas, ``<br>`` vira quebra de linha,
conteúdo de ``<script>`` e ``<style>`` ignorado. Nenhuma outra alteração.
``aparar_pontas`` tira só espaço, espaço inseparável, tabulação e quebras das duas pontas.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser

METODO_HTML = "html_v1"
PONTAS = " \t\r\n\xa0"
_IGNORADAS = frozenset({"script", "style"})


class _Texto(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self._ignorando = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _IGNORADAS:
            self._ignorando += 1
        elif tag == "br" and not self._ignorando:
            self.partes.append("\n")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "br" and not self._ignorando:
            self.partes.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _IGNORADAS and self._ignorando:
            self._ignorando -= 1

    def handle_data(self, data: str) -> None:
        if not self._ignorando:
            self.partes.append(data)


def texto_html_v1(fragmento: str) -> str:
    """Texto do fragmento HTML pela regra ``html_v1``."""
    leitor = _Texto()
    leitor.feed(fragmento)
    leitor.close()
    return "".join(leitor.partes)


def aparar_pontas(texto: str) -> str:
    """Tira espaço, espaço inseparável, tabulação e quebras só do começo e do fim."""
    return texto.strip(PONTAS)


@dataclass(frozen=True)
class Secao:
    """Par ``div.titulo`` + ``div.parCOM`` seguinte, com o HTML interno de cada um."""

    titulo_html: str
    conteudo_html: str

    @property
    def titulo(self) -> str:
        """Título em ``html_v1`` com todos os espaços das pontas removidos (é só rótulo)."""
        return texto_html_v1(self.titulo_html).strip()


class _Secoes(HTMLParser):
    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonte = fonte
        self._inicios_de_linha = [0]
        for i, c in enumerate(fonte):
            if c == "\n":
                self._inicios_de_linha.append(i + 1)
        self._pilha: list[tuple[str, int]] = []
        self._titulo_pendente: str | None = None
        self.secoes: list[Secao] = []

    def _posicao(self) -> int:
        linha, coluna = self.getpos()
        return self._inicios_de_linha[linha - 1] + coluna

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "div":
            return
        classes = (dict(attrs).get("class") or "").split()
        papel = "titulo" if "titulo" in classes else "parCOM" if "parCOM" in classes else ""
        inicio = self._posicao() + len(self.get_starttag_text() or "")
        if papel == "parCOM" and self._titulo_pendente is None:
            papel = ""
        if papel == "titulo":
            self._titulo_pendente = None
        self._pilha.append((papel, inicio))

    def handle_endtag(self, tag: str) -> None:
        if tag != "div" or not self._pilha:
            return
        papel, inicio = self._pilha.pop()
        interno = self._fonte[inicio : self._posicao()]
        if papel == "titulo":
            self._titulo_pendente = interno
        elif papel == "parCOM" and self._titulo_pendente is not None:
            self.secoes.append(Secao(self._titulo_pendente, interno))
            self._titulo_pendente = None


def secoes(html: str) -> list[Secao]:
    """Seções ``div.titulo`` seguidas de ``div.parCOM``, na ordem da página."""
    leitor = _Secoes(html)
    leitor.feed(html)
    leitor.close()
    return leitor.secoes
