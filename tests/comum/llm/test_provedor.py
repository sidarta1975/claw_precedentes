import pytest

from claw_precedentes.comum.llm.falso import ProvedorFalso
from claw_precedentes.comum.llm.provedor import ProvedorLLM, ProvedorNuloError, exigir_provedor


class _Indisponivel:
    identificador = "real:x"

    def gerar(self, prompt: str, schema: object = None) -> str:
        return ""

    def esta_disponivel(self) -> bool:
        return False


def test_falso_devolve_em_ordem_e_registra_prompts() -> None:
    p = ProvedorFalso(["a", "b"])
    provedor: ProvedorLLM = p
    assert provedor.gerar("p1") == "a" and provedor.gerar("p2", {"type": "object"}) == "b"
    assert p.chamadas == ["p1", "p2"]
    with pytest.raises(RuntimeError):
        provedor.gerar("p3")


def test_exigir_aceita_provedor_real() -> None:
    exigir_provedor(ProvedorFalso([], identificador="ollama:modelo"))


def test_exigir_recusa_nulo_e_indisponivel() -> None:
    with pytest.raises(ProvedorNuloError):
        exigir_provedor(ProvedorFalso([], identificador="nulo"))
    with pytest.raises(ProvedorNuloError):
        exigir_provedor(_Indisponivel())
