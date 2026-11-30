# copiado de jurimetria_comum/llm/provedor.py v0.1 em 2026-11-28 para claw_precedentes — não editar sem registrar divergência no CHANGELOG do projeto
# jurimetria_comum/llm/provedor.py — v0.1
# origem: lex_hub/core/interfaces/__init__.py (ProvedorLLM), copiado em 2026-10-21 e convertido
# de ABC em Protocol, com `identificador` como propriedade.
"""Interface de provedor de LLM; cada projeto embrulha o seu cliente nela."""

from collections.abc import Mapping
from typing import Protocol

IDENTIFICADOR_NULO = "nulo"


class ProvedorLLM(Protocol):
    """Contrato mínimo de um provedor de LLM."""

    def gerar(self, prompt: str, schema: Mapping[str, object] | None = None) -> str:
        """Envia o prompt e devolve a resposta em texto (JSON se houver schema)."""
        ...

    @property
    def identificador(self) -> str:
        """Identificador estável do provedor, por exemplo `servico:modelo`."""
        ...

    def esta_disponivel(self) -> bool:
        """True se o provedor tem a configuração mínima para atender chamadas."""
        ...


class ProvedorNuloError(RuntimeError):
    """Provedor indisponível ou nulo onde se exige um real."""


def exigir_provedor(p: ProvedorLLM) -> None:
    """Levanta `ProvedorNuloError` se o provedor não está disponível ou é o nulo."""
    if p.identificador == IDENTIFICADOR_NULO or not p.esta_disponivel():
        raise ProvedorNuloError(f"provedor sem LLM real: {p.identificador!r}")
