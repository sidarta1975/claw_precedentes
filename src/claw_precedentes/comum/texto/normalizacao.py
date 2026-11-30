# copiado de jurimetria_comum/texto/normalizacao.py v0.2 em 2026-11-28 para claw_precedentes — não editar sem registrar divergência no CHANGELOG do projeto
# jurimetria_comum/texto/normalizacao.py — v0.2
"""Normalização de texto para comparação: caixa, acento, pontuação, números e nomes de pessoa."""

import re
import unicodedata

_NUMERO = re.compile(r"\d+(?:[.,/:\-]\d+)*")
_FORA = re.compile(r"[^\w#@\s]|_")
_ESPACOS = re.compile(r"\s+")
_PALAVRA = re.compile(r"\S+")
_NUCLEO = re.compile(r"^(\W*)(\w+)(.*)$", re.DOTALL)
_SA_ABREVIADO = re.compile(r"(?<!\w)s\s*[./]\s*a(?!\w)")
_FIM_DE_FRASE = (".", "!", "?")
# partículas que não distinguem um nome (comparadas sem acento, em minúsculas)
_PARTICULAS = frozenset(
    {"de", "da", "do", "das", "dos", "e", "di", "del", "della", "van", "von", "y"}
)
# títulos e cargos que precedem o nome em cabeçalhos de decisão
_TITULOS = frozenset(
    {
        "dr",
        "dra",
        "des",
        "desa",
        "desembargador",
        "desembargadora",
        "juiz",
        "juiza",
        "juizo",
        "ministro",
        "ministra",
        "relator",
        "relatora",
        "exmo",
        "exma",
        "sr",
        "sra",
        "mm",
        "mma",
        "federal",
        "substituto",
        "substituta",
        "convocado",
        "convocada",
    }
)
# sufixos societários e abreviações que não distinguem um ente
_SUFIXOS_ENTE = frozenset({"sa", "ltda", "ltd", "me", "epp", "eireli", "cia", "co", "inc", "llc"})


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def _mascarar_nomes(texto: str) -> str:
    """Troca por '@' as palavras iniciadas em maiúscula fora do começo de frase."""
    palavras: list[str] = []
    inicio_de_frase = True
    for achado in _PALAVRA.finditer(texto):
        palavra = achado.group(0)
        partes = _NUCLEO.match(palavra)
        if partes and not inicio_de_frase and partes.group(2)[0].isupper():
            palavra = partes.group(1) + "@" + partes.group(3)
        palavras.append(palavra)
        inicio_de_frase = palavra.endswith(_FIM_DE_FRASE)
    return " ".join(palavras)


def normalizar(
    texto: str, remover_numeros: bool = True, remover_nomes_proprios: bool = False
) -> str:
    """Minúsculas, sem acento, sem pontuação, espaços colapsados; números viram '#'."""
    if remover_nomes_proprios:
        texto = _mascarar_nomes(unicodedata.normalize("NFC", texto))
    texto = _sem_acento(texto).lower()
    if remover_numeros:
        texto = _NUMERO.sub(" # ", texto)
    texto = _FORA.sub(" ", texto)
    texto = _ESPACOS.sub(" ", texto).strip()
    if remover_nomes_proprios:
        texto = re.sub(r"(?:@ )+@(?= |$)", "@", texto)
    return texto


def tokens(texto: str) -> list[str]:
    """Palavras do texto normalizado com os padrões de `normalizar`."""
    return normalizar(texto).split()


def normalizar_nome(texto: str, pessoa: bool = True) -> str:
    """Chave de nome de pessoa (sem título) ou de ente (sem S.A., S/A, LTDA), sem partículas."""
    base = _sem_acento(unicodedata.normalize("NFC", texto)).lower()
    if not pessoa:
        base = _SA_ABREVIADO.sub("sa", base)
    base = _FORA.sub(" ", base)
    descartar = _PARTICULAS | (_TITULOS if pessoa else _SUFIXOS_ENTE)
    palavras = [p for p in base.split() if p not in descartar]
    return " ".join(palavras)
