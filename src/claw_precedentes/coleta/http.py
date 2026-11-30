"""Cliente HTTP educado: identificação, robots.txt, intervalo e novas tentativas."""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from claw_precedentes import __version__
from claw_precedentes.config import Config

log = logging.getLogger(__name__)
ESPERAS_S = (1.0, 2.0, 4.0)


class AcessoProibido(RuntimeError):
    """O robots.txt do domínio não permite o endereço."""


class AcessoBloqueado(AcessoProibido):
    """O site respondeu com um desafio anti-robô (bloqueio que nunca se contorna)."""


class FalhaDeAcesso(RuntimeError):
    """O endereço não respondeu depois de todas as tentativas."""


def identificacao(config: Config) -> str:
    return f"claw_precedentes/{__version__} (+{config.contato_robo})"


class ClienteHttp:
    """Uma conexão por domínio; robots.txt lido uma vez por execução."""

    def __init__(
        self,
        config: Config,
        transporte: httpx.BaseTransport | None = None,
        dormir: Callable[[float], None] = time.sleep,
        relogio: Callable[[], float] = time.monotonic,
        aleatorio: random.Random | None = None,
    ) -> None:
        self._config = config
        self._transporte = transporte
        self._dormir = dormir
        self._relogio = relogio
        self._aleatorio = aleatorio or random.Random()
        self._clientes: dict[str, httpx.Client] = {}
        self._robots: dict[str, RobotFileParser] = {}
        self._ultimo_acesso: dict[str, float] = {}
        self.agente = identificacao(config)

    def __enter__(self) -> ClienteHttp:
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()

    def fechar(self) -> None:
        for cliente in self._clientes.values():
            cliente.close()
        self._clientes.clear()

    def _cliente(self, dominio: str) -> httpx.Client:
        if dominio not in self._clientes:
            self._clientes[dominio] = httpx.Client(
                headers={"User-Agent": self.agente},
                timeout=60.0,
                follow_redirects=True,
                limits=httpx.Limits(max_connections=1),
                transport=self._transporte,
            )
        return self._clientes[dominio]

    def _esperar_vez(self, dominio: str) -> None:
        ultimo = self._ultimo_acesso.get(dominio)
        if ultimo is not None:
            intervalo = max(
                self._aleatorio.uniform(self._config.intervalo_min_s, self._config.intervalo_max_s),
                self._crawl_delay(dominio),
            )
            falta = intervalo - (self._relogio() - ultimo)
            if falta > 0:
                self._dormir(falta)
        self._ultimo_acesso[dominio] = self._relogio()

    def _crawl_delay(self, dominio: str) -> float:
        robots = self._robots.get(dominio)
        if robots is None:
            return 0.0
        atraso = robots.crawl_delay(self.agente)
        try:
            return max(0.0, float(atraso)) if atraso is not None else 0.0
        except (TypeError, ValueError):
            return 0.0

    def _tentar(self, url: str, dados: dict[str, str] | None = None) -> httpx.Response:
        dominio = urlsplit(url).netloc
        tentativas = max(1, self._config.tentativas)
        ultimo_erro = ""
        for n in range(tentativas):
            self._esperar_vez(dominio)
            espera = ESPERAS_S[min(n, len(ESPERAS_S) - 1)]
            cliente = self._cliente(dominio)
            cliente.cookies.clear()  # nenhum cookie é reenviado ao site
            try:
                if dados is None:
                    resposta = cliente.get(url)
                else:
                    resposta = cliente.post(url, data=dados)
            except httpx.TransportError as erro:
                ultimo_erro = f"{type(erro).__name__}: {erro}"
            else:
                if resposta.status_code < 500:
                    return resposta
                ultimo_erro = f"HTTP {resposta.status_code}"
                espera = _retry_after(resposta, espera)
            if n + 1 < tentativas:
                log.warning("tentativa %d falhou em %s (%s)", n + 1, url, ultimo_erro)
                self._dormir(espera)
        raise FalhaDeAcesso(f"{url}: {ultimo_erro}")

    def _robots_do(self, url: str) -> RobotFileParser:
        partes = urlsplit(url)
        dominio = partes.netloc
        if dominio not in self._robots:
            robots = RobotFileParser()
            endereco = f"{partes.scheme}://{dominio}/robots.txt"
            try:
                resposta = self._tentar(endereco)
            except FalhaDeAcesso:
                robots.parse([])
            else:
                if resposta.status_code in (401, 403):
                    robots.parse(["User-agent: *", "Disallow: /"])
                elif resposta.status_code >= 400:
                    robots.parse([])
                else:
                    robots.parse(resposta.text.splitlines())
            self._robots[dominio] = robots
        return self._robots[dominio]

    def obter(self, url: str) -> httpx.Response:
        """GET educado. Levanta ``AcessoProibido`` ou ``FalhaDeAcesso``."""
        return self._pedir(url, None)

    def postar(self, url: str, dados: dict[str, str]) -> httpx.Response:
        """POST de formulário, com as mesmas regras do GET (robots, intervalo, desafio)."""
        return self._pedir(url, dados)

    def _pedir(self, url: str, dados: dict[str, str] | None) -> httpx.Response:
        if not self._robots_do(url).can_fetch(self.agente, url):
            raise AcessoProibido(url)
        resposta = self._tentar(url, dados)
        if _e_desafio(resposta):
            raise AcessoBloqueado(f"{url} (HTTP {resposta.status_code}, desafio anti-robô)")
        return resposta


def _e_desafio(resposta: httpx.Response) -> bool:
    valor: str = resposta.headers.get("cf-mitigated", "")
    return valor.strip().lower() == "challenge"


def _retry_after(resposta: httpx.Response, padrao: float) -> float:
    valor = resposta.headers.get("Retry-After", "")
    try:
        return max(padrao, float(valor))
    except ValueError:
        return padrao
