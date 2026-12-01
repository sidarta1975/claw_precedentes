"""Cliente HTTP educado: identificação, robots.txt, intervalo e novas tentativas.

Redirecionamentos não são seguidos pelo ``httpx``: o cliente segue cada salto (até
``MAX_REDIRECIONAMENTOS``), e cada endereço de destino passa pelo ``robots.txt`` do seu
domínio, pelo intervalo e pela detecção de desafio, como um pedido novo.
"""

from __future__ import annotations

import logging
import random
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
import truststore

from claw_precedentes import __version__
from claw_precedentes.config import Config

log = logging.getLogger(__name__)
ESPERAS_S = (1.0, 2.0, 4.0)
MAX_REDIRECIONAMENTOS = 5
_REDIRECIONAMENTOS = frozenset({301, 302, 303, 307, 308})


def contexto_tls() -> ssl.SSLContext:
    """Contexto TLS com os certificados do sistema (truststore), sempre verificando."""
    contexto = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    contexto.check_hostname = True
    contexto.verify_mode = ssl.CERT_REQUIRED
    return contexto


@dataclass(frozen=True)
class CorpoJson:
    """Corpo de POST enviado como JSON (``postar_json``)."""

    conteudo: dict[str, Any]


Corpo = dict[str, str] | CorpoJson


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
        self._bloqueios: dict[str, str] = {}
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
                verify=contexto_tls(),
                timeout=60.0,
                follow_redirects=False,
                limits=httpx.Limits(max_connections=1),
                transport=self._transporte,
            )
        return self._clientes[dominio]

    def _esperar_vez(self, dominio: str) -> None:
        ultimo = self._ultimo_acesso.get(dominio)
        if ultimo is not None:
            intervalo = max(
                self._aleatorio.uniform(*self._config.intervalo_de(dominio.lower())),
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

    def _tentar(self, url: str, dados: Corpo | None = None) -> httpx.Response:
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
                elif isinstance(dados, CorpoJson):
                    resposta = cliente.post(url, json=dados.conteudo)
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
                for _ in range(MAX_REDIRECIONAMENTOS):
                    destino = _destino(resposta, endereco)
                    if destino is None:
                        break
                    endereco = destino
                    resposta = self._tentar(endereco)
            except FalhaDeAcesso:
                robots.parse([])
            else:
                if _e_desafio(resposta):
                    robots.parse(["User-agent: *", "Disallow: /"])
                    self._bloqueios[dominio] = (
                        f"{endereco} (HTTP {resposta.status_code}, desafio anti-robô no robots.txt)"
                    )
                elif resposta.status_code in (401, 403):
                    robots.parse(["User-agent: *", "Disallow: /"])
                elif resposta.status_code >= 400:
                    robots.parse([])
                else:
                    robots.parse(resposta.text.removeprefix("\ufeff").splitlines())
            self._robots[dominio] = robots
        return self._robots[dominio]

    def obter(self, url: str) -> httpx.Response:
        """GET educado. Levanta ``AcessoProibido`` ou ``FalhaDeAcesso``."""
        return self._pedir(url, None)

    def postar(self, url: str, dados: dict[str, str]) -> httpx.Response:
        """POST de formulário, com as mesmas regras do GET (robots, intervalo, desafio)."""
        return self._pedir(url, dados)

    def postar_json(self, url: str, conteudo: dict[str, Any]) -> httpx.Response:
        """POST com corpo JSON, com as mesmas regras do GET (robots, intervalo, desafio)."""
        return self._pedir(url, CorpoJson(conteudo))

    def _pedir(self, url: str, dados: Corpo | None) -> httpx.Response:
        for _ in range(MAX_REDIRECIONAMENTOS + 1):
            robots = self._robots_do(url)
            bloqueio = self._bloqueios.get(urlsplit(url).netloc)
            if bloqueio is not None:
                raise AcessoBloqueado(bloqueio)
            if not robots.can_fetch(self.agente, url):
                raise AcessoProibido(url)
            resposta = self._tentar(url, dados)
            if _e_desafio(resposta):
                raise AcessoBloqueado(f"{url} (HTTP {resposta.status_code}, desafio anti-robô)")
            destino = _destino(resposta, url)
            if destino is None:
                return resposta
            log.info("redirecionamento %s: %s -> %s", resposta.status_code, url, destino)
            if resposta.status_code not in (307, 308):
                dados = None  # 301/302/303: o destino é pedido por GET
            url = destino
        raise FalhaDeAcesso(f"{url}: mais de {MAX_REDIRECIONAMENTOS} redirecionamentos")


def _destino(resposta: httpx.Response, url: str) -> str | None:
    """Endereço absoluto do redirecionamento, ou ``None`` se a resposta não redireciona."""
    if resposta.status_code not in _REDIRECIONAMENTOS:
        return None
    local = resposta.headers.get("Location", "").strip()
    return urljoin(url, local) if local else None


def _e_desafio(resposta: httpx.Response) -> bool:
    """Desafio anti-robô: Cloudflare (``cf-mitigated: challenge``), AWS WAF
    (``x-amzn-waf-action``) ou HTTP 202 sem corpo (forma do desafio do AWS WAF)."""
    valor: str = resposta.headers.get("cf-mitigated", "")
    if valor.strip().lower() == "challenge":
        return True
    if resposta.headers.get("x-amzn-waf-action"):
        return True
    return resposta.status_code == 202 and not resposta.content.strip()


def _retry_after(resposta: httpx.Response, padrao: float) -> float:
    valor = resposta.headers.get("Retry-After", "")
    try:
        return max(padrao, float(valor))
    except ValueError:
        return padrao
