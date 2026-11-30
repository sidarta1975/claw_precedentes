# copiado de jurimetria_comum/texto/lsh.py v0.2 em 2026-11-28 para claw_precedentes — não editar sem registrar divergência no CHANGELOG do projeto
# jurimetria_comum/texto/lsh.py — v0.2
"""Índice LSH por bandas sobre assinaturas MinHash."""

from claw_precedentes.comum.texto.minhash import Assinatura, similaridade


def parametros_para_limiar(n_hashes: int, limiar: float, recall: float = 0.95) -> tuple[int, int]:
    """Escolhe (bandas, linhas) mais seletivos que ainda dão `recall` de candidato em `limiar`."""
    if n_hashes < 1:
        raise ValueError("n_hashes deve ser >= 1")
    if not 0 < limiar <= 1:
        raise ValueError("limiar deve estar em (0, 1]")
    for linhas in range(n_hashes, 0, -1):
        bandas = n_hashes // linhas
        if 1 - (1 - limiar**linhas) ** bandas >= recall:
            return bandas, linhas
    return n_hashes, 1


class IndiceLSH:
    """Índice de candidatos: duas assinaturas coincidindo numa banda inteira são candidatas."""

    def __init__(self, bandas: int = 16, linhas: int = 8) -> None:
        """Cria o índice com `bandas` faixas de `linhas` valores cada."""
        if bandas < 1 or linhas < 1:
            raise ValueError("bandas e linhas devem ser >= 1")
        self._bandas = bandas
        self._linhas = linhas
        self._baldes: dict[tuple[int, tuple[int, ...]], list[str]] = {}
        self._assinaturas: dict[str, Assinatura] = {}

    def _validar(self, assinatura: Assinatura) -> None:
        if assinatura.n_hashes < self._bandas * self._linhas:
            raise ValueError("assinatura tem menos valores que bandas * linhas")
        for outra in self._assinaturas.values():
            if (outra.k, outra.n_hashes, outra.semente, outra.modo) != (
                assinatura.k,
                assinatura.n_hashes,
                assinatura.semente,
                assinatura.modo,
            ):
                raise ValueError("assinatura com parâmetros diferentes dos do índice")
            break

    def _chaves(self, assinatura: Assinatura) -> list[tuple[int, tuple[int, ...]]]:
        return [
            (banda, assinatura.valores[banda * self._linhas : (banda + 1) * self._linhas])
            for banda in range(self._bandas)
        ]

    def adicionar(self, id: str, assinatura: Assinatura) -> None:
        """Indexa a assinatura sob o id; id repetido ou parâmetros incompatíveis levantam."""
        if id in self._assinaturas:
            raise ValueError(f"id já indexado: {id!r}")
        self._validar(assinatura)
        self._assinaturas[id] = assinatura
        for chave in self._chaves(assinatura):
            self._baldes.setdefault(chave, []).append(id)

    def candidatos(self, assinatura: Assinatura) -> set[str]:
        """Ids indexados que coincidem com a assinatura em ao menos uma banda."""
        self._validar(assinatura)
        achados: set[str] = set()
        for chave in self._chaves(assinatura):
            achados.update(self._baldes.get(chave, ()))
        return achados

    def pares(self, limiar: float) -> list[tuple[str, str, float]]:
        """Pares candidatos com similaridade estimada >= limiar, do mais ao menos parecido."""
        vistos: set[tuple[str, str]] = set()
        achados: list[tuple[str, str, float]] = []
        for ids in self._baldes.values():
            if len(ids) < 2:
                continue
            ordenados = sorted(ids)
            for i, a in enumerate(ordenados):
                for b in ordenados[i + 1 :]:
                    if (a, b) in vistos:
                        continue
                    vistos.add((a, b))
                    sim = similaridade(self._assinaturas[a], self._assinaturas[b])
                    if sim >= limiar:
                        achados.append((a, b, sim))
        achados.sort(key=lambda p: (-p[2], p[0], p[1]))
        return achados
