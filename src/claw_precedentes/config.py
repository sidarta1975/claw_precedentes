"""Leitura e validação da configuração em TOML."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
NIVEIS_LOG = frozenset({"DEBUG", "INFO", "WARNING", "ERROR"})


class ConfigInvalida(ValueError):
    """Configuração ausente ou com valor inválido."""


@dataclass(frozen=True)
class Config:
    """Configuração do coletor, já validada."""

    pasta_dados: Path
    contato_robo: str
    intervalo_min_s: float
    intervalo_max_s: float
    tentativas: int
    nivel_log: str
    intervalo_por_dominio: dict[str, tuple[float, float]] = field(default_factory=dict)
    destino_copia: Path | None = None

    def intervalo_de(self, dominio: str) -> tuple[float, float]:
        """(mínimo, máximo) em segundos para o domínio; o geral quando não há um próprio."""
        return self.intervalo_por_dominio.get(dominio, (self.intervalo_min_s, self.intervalo_max_s))


def _numero(dados: dict[str, object], chave: str, padrao: float) -> float:
    valor = dados.get(chave, padrao)
    if isinstance(valor, bool) or not isinstance(valor, int | float) or valor < 0:
        raise ConfigInvalida(f"{chave} deve ser um número maior ou igual a zero")
    return float(valor)


def _intervalos_por_dominio(dados: dict[str, object]) -> dict[str, tuple[float, float]]:
    tabela = dados.get("intervalo_por_dominio", {})
    if not isinstance(tabela, dict):
        raise ConfigInvalida("intervalo_por_dominio deve ser uma tabela de domínios")
    resultado: dict[str, tuple[float, float]] = {}
    for dominio, valores in tabela.items():
        if not isinstance(valores, dict) or set(valores) != {"intervalo_min_s", "intervalo_max_s"}:
            raise ConfigInvalida(
                f"intervalo_por_dominio.{dominio} precisa de intervalo_min_s e intervalo_max_s"
            )
        minimo = _numero(valores, "intervalo_min_s", 0)
        maximo = _numero(valores, "intervalo_max_s", 0)
        if minimo > maximo:
            raise ConfigInvalida(f"intervalo_por_dominio.{dominio}: mínimo maior que máximo")
        resultado[str(dominio).lower()] = (minimo, maximo)
    return resultado


def validar(dados: dict[str, object], raiz: Path = RAIZ) -> Config:
    """Valida o conteúdo lido do TOML e devolve a configuração."""
    pasta = dados.get("pasta_dados", "dados")
    if not isinstance(pasta, str) or not pasta.strip():
        raise ConfigInvalida("pasta_dados deve ser um texto não vazio")
    contato = dados.get("contato_robo")
    if not isinstance(contato, str) or not contato.strip():
        raise ConfigInvalida("contato_robo é obrigatório")
    minimo = _numero(dados, "intervalo_min_s", 2)
    maximo = _numero(dados, "intervalo_max_s", 5)
    if minimo > maximo:
        raise ConfigInvalida("intervalo_min_s não pode ser maior que intervalo_max_s")
    tentativas = dados.get("tentativas", 3)
    if isinstance(tentativas, bool) or not isinstance(tentativas, int) or tentativas < 1:
        raise ConfigInvalida("tentativas deve ser um inteiro maior ou igual a 1")
    nivel = dados.get("nivel_log", "INFO")
    if not isinstance(nivel, str) or nivel.upper() not in NIVEIS_LOG:
        raise ConfigInvalida(f"nivel_log deve ser um de {sorted(NIVEIS_LOG)}")
    caminho = Path(pasta)
    if not caminho.is_absolute():
        caminho = raiz / caminho
    destino = dados.get("destino_copia")
    if destino is not None and (not isinstance(destino, str) or not destino.strip()):
        raise ConfigInvalida("destino_copia deve ser um texto não vazio")
    destino_copia = Path(destino) if isinstance(destino, str) else None
    if destino_copia is not None and not destino_copia.is_absolute():
        destino_copia = raiz / destino_copia
    return Config(
        pasta_dados=caminho,
        contato_robo=contato.strip(),
        intervalo_min_s=minimo,
        intervalo_max_s=maximo,
        tentativas=tentativas,
        nivel_log=nivel.upper(),
        intervalo_por_dominio=_intervalos_por_dominio(dados),
        destino_copia=destino_copia,
    )


def carregar_config(raiz: Path = RAIZ) -> Config:
    """Lê config/config.toml ou, se não existir, config/config_exemplo.toml."""
    for nome in ("config.toml", "config_exemplo.toml"):
        arquivo = raiz / "config" / nome
        if arquivo.exists():
            with arquivo.open("rb") as f:
                return validar(tomllib.load(f), raiz)
    raise ConfigInvalida("nenhum arquivo de configuração encontrado em config/")
