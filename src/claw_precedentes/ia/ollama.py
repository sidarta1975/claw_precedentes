"""Provedor ``ProvedorLLM`` para o Ollama local (``/api/generate``), sem dado saindo da máquina."""

from __future__ import annotations

import json
from collections.abc import Mapping

import httpx


class PromptCortado(RuntimeError):
    """O Ollama leu menos que o prompt inteiro (``prompt_eval_count`` perto do ``num_ctx``)."""


class ProvedorOllama:
    """Chama ``http://localhost:<porta>/api/generate`` com temperatura e ``num_ctx`` fixos."""

    def __init__(
        self, modelo: str, porta: int, num_ctx: int, temperatura: float = 0.0, tempo_s: float = 300
    ) -> None:
        self.modelo = modelo
        self.url = f"http://localhost:{porta}"
        self.opcoes = {"temperature": temperatura, "num_ctx": num_ctx, "seed": 0}
        self._cliente = httpx.Client(timeout=tempo_s)

    def gerar(self, prompt: str, schema: Mapping[str, object] | None = None) -> str:
        """Resposta do modelo (texto), com saída em JSON quando há ``schema``."""
        corpo: dict[str, object] = {
            "model": self.modelo,
            "prompt": prompt,
            "stream": False,
            "options": self.opcoes,
        }
        if schema is not None:
            corpo["format"] = dict(schema)
        resposta = self._cliente.post(f"{self.url}/api/generate", content=json.dumps(corpo))
        resposta.raise_for_status()
        dados = resposta.json()
        lidos = int(dados.get("prompt_eval_count") or 0)
        if lidos >= 0.98 * int(self.opcoes["num_ctx"]):
            raise PromptCortado(
                f"prompt_eval_count {lidos} perto do num_ctx {self.opcoes['num_ctx']}"
            )
        return str(dados["response"])

    @property
    def identificador(self) -> str:
        """Modelo e opções, para registro."""
        return (
            f"ollama:{self.modelo}:num_ctx={self.opcoes['num_ctx']}:t={self.opcoes['temperature']}"
        )

    def esta_disponivel(self) -> bool:
        """Verdadeiro se o servidor responde em ``/api/tags``."""
        try:
            return self._cliente.get(f"{self.url}/api/tags").status_code == 200
        except httpx.HTTPError:
            return False

    def fechar(self) -> None:
        """Fecha a conexão."""
        self._cliente.close()
