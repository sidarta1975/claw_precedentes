# copiado de jurimetria_comum/llm/falso.py v0.1 em 2026-11-28 para claw_precedentes — não editar sem registrar divergência no CHANGELOG do projeto
# jurimetria_comum/llm/falso.py — v0.1
"""Provedor falso para testes: devolve respostas prontas em ordem."""

from collections.abc import Mapping, Sequence


class ProvedorFalso:
    """Devolve as respostas em ordem e registra os prompts recebidos em `chamadas`."""

    def __init__(self, respostas: Sequence[str], identificador: str = "falso") -> None:
        """Guarda as respostas e o identificador."""
        self._respostas = list(respostas)
        self._identificador = identificador
        self.chamadas: list[str] = []

    def gerar(self, prompt: str, schema: Mapping[str, object] | None = None) -> str:
        """Registra o prompt e devolve a próxima resposta."""
        indice = len(self.chamadas)
        self.chamadas.append(prompt)
        if indice >= len(self._respostas):
            raise RuntimeError("ProvedorFalso sem respostas restantes")
        return self._respostas[indice]

    @property
    def identificador(self) -> str:
        """Identificador informado na criação."""
        return self._identificador

    def esta_disponivel(self) -> bool:
        """Sempre disponível."""
        return True
