from pathlib import Path

import httpx
import pytest

from claw_precedentes.coleta.http import AcessoBloqueado, AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.config import Config


def _config(tmp_path: Path, tentativas: int = 3) -> Config:
    return Config(tmp_path, "robo@exemplo.invalid", 2.0, 5.0, tentativas, "INFO")


def _cliente(
    tmp_path: Path,
    rotas: dict[str, list[httpx.Response]],
    esperas: list[float],
    tentativas: int = 3,
) -> tuple[ClienteHttp, list[httpx.Request]]:
    pedidos: list[httpx.Request] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        fila = rotas.get(str(pedido.url))
        if not fila:
            return httpx.Response(404)
        return fila.pop(0) if len(fila) > 1 else fila[0]

    cliente = ClienteHttp(
        _config(tmp_path, tentativas),
        transporte=httpx.MockTransport(responder),
        dormir=esperas.append,
        relogio=lambda: 0.0,
    )
    return cliente, pedidos


def test_identificacao_e_intervalo(tmp_path: Path) -> None:
    esperas: list[float] = []
    cliente, pedidos = _cliente(tmp_path, {"https://x.invalid/a": [httpx.Response(200)]}, esperas)
    with cliente:
        assert cliente.obter("https://x.invalid/a").status_code == 200
        cliente.obter("https://x.invalid/a")
    assert pedidos[0].url.path == "/robots.txt"
    assert pedidos[1].headers["User-Agent"] == "claw_precedentes/0.1.0 (+robo@exemplo.invalid)"
    assert all(2.0 <= e <= 5.0 for e in esperas)
    assert len(esperas) == 2


def test_robots_proibe(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/robots.txt": [httpx.Response(200, text="User-agent: *\nDisallow: /")]
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente, pytest.raises(AcessoProibido):
        cliente.obter("https://x.invalid/a")
    assert len(pedidos) == 1


def test_robots_com_bom_continua_proibindo(tmp_path: Path) -> None:
    texto = "﻿User-agent: *\nDisallow: /Segmento/\n"
    rotas = {
        "https://x.invalid/robots.txt": [
            httpx.Response(
                200, content=texto.encode("utf-8"), headers={"content-type": "text/plain"}
            )
        ],
        "https://x.invalid/livre": [httpx.Response(200)],
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente:
        with pytest.raises(AcessoProibido):
            cliente.obter("https://x.invalid/Segmento/a")
        assert cliente.obter("https://x.invalid/livre").status_code == 200
    assert [p.url.path for p in pedidos] == ["/robots.txt", "/livre"]


def test_robots_lido_uma_vez(tmp_path: Path) -> None:
    cliente, pedidos = _cliente(tmp_path, {"https://x.invalid/a": [httpx.Response(200)]}, [])
    with cliente:
        for _ in range(3):
            cliente.obter("https://x.invalid/a")
    assert sum(p.url.path == "/robots.txt" for p in pedidos) == 1


def test_novas_tentativas_e_retry_after(tmp_path: Path) -> None:
    esperas: list[float] = []
    rotas = {
        "https://x.invalid/a": [
            httpx.Response(503),
            httpx.Response(503, headers={"Retry-After": "10"}),
            httpx.Response(200),
        ]
    }
    cliente, _ = _cliente(tmp_path, rotas, esperas)
    with cliente:
        assert cliente.obter("https://x.invalid/a").status_code == 200
    assert 1.0 in esperas
    assert 10.0 in esperas


def test_desiste(tmp_path: Path) -> None:
    rotas = {"https://x.invalid/a": [httpx.Response(500)]}
    cliente, _ = _cliente(tmp_path, rotas, [], tentativas=2)
    with cliente, pytest.raises(FalhaDeAcesso):
        cliente.obter("https://x.invalid/a")


def test_crawl_delay_maior_que_config(tmp_path: Path) -> None:
    esperas: list[float] = []
    rotas = {
        "https://x.invalid/robots.txt": [
            httpx.Response(200, text="User-agent: *\nDisallow: /api/\nCrawl-Delay: 10")
        ],
        "https://x.invalid/a": [httpx.Response(200)],
    }
    cliente, _ = _cliente(tmp_path, rotas, esperas)
    with cliente:
        cliente.obter("https://x.invalid/a")
        cliente.obter("https://x.invalid/a")
    assert esperas == [10.0, 10.0]


def test_config_maior_que_crawl_delay(tmp_path: Path) -> None:
    esperas: list[float] = []
    rotas = {
        "https://x.invalid/robots.txt": [httpx.Response(200, text="User-agent: *\nCrawl-delay: 1")],
        "https://x.invalid/a": [httpx.Response(200)],
    }
    cliente, _ = _cliente(tmp_path, rotas, esperas)
    with cliente:
        cliente.obter("https://x.invalid/a")
    assert len(esperas) == 1
    assert 2.0 <= esperas[0] <= 5.0


def test_desafio_anti_robo_e_bloqueio(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/a": [
            httpx.Response(403, headers={"cf-mitigated": "challenge"}, text="Enable JavaScript")
        ]
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente, pytest.raises(AcessoBloqueado, match="desafio anti-robô"):
        cliente.obter("https://x.invalid/a")
    assert sum(p.url.path == "/a" for p in pedidos) == 1
    assert issubclass(AcessoBloqueado, AcessoProibido)


def test_403_sem_desafio_nao_e_bloqueio(tmp_path: Path) -> None:
    cliente, _ = _cliente(tmp_path, {"https://x.invalid/a": [httpx.Response(403)]}, [])
    with cliente:
        assert cliente.obter("https://x.invalid/a").status_code == 403


def test_postar_respeita_robots_e_nao_reenvia_cookie(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/robots.txt": [httpx.Response(200, text="User-agent: *\nDisallow: /p")],
        "https://x.invalid/dados": [
            httpx.Response(200, json=[1], headers={"Set-Cookie": "sessao=abc; Path=/"})
        ],
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente:
        assert cliente.postar("https://x.invalid/dados", {"tipo": "com"}).json() == [1]
        cliente.postar("https://x.invalid/dados", {"tipo": "sem"})
        with pytest.raises(AcessoProibido):
            cliente.postar("https://x.invalid/proibido", {"a": "b"})
    posts = [p for p in pedidos if p.method == "POST"]
    assert [p.content for p in posts] == [b"tipo=com", b"tipo=sem"]
    assert all("cookie" not in p.headers for p in posts)


def test_redirecionamento_para_dominio_proibido_nao_e_seguido(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/sumulas": [
            httpx.Response(302, headers={"Location": "https://y.invalid/?tipo=SUM"})
        ],
        "https://y.invalid/robots.txt": [httpx.Response(200, text="User-agent: *\nDisallow: /")],
        "https://y.invalid/?tipo=SUM": [httpx.Response(200, text="não deveria ser lido")],
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente, pytest.raises(AcessoProibido, match="y.invalid"):
        cliente.obter("https://x.invalid/sumulas")
    assert [str(p.url) for p in pedidos] == [
        "https://x.invalid/robots.txt",
        "https://x.invalid/sumulas",
        "https://y.invalid/robots.txt",
    ]


def test_redirecionamento_permitido_e_seguido_com_intervalo(tmp_path: Path) -> None:
    esperas: list[float] = []
    rotas = {
        "https://x.invalid/a": [httpx.Response(301, headers={"Location": "/b"})],
        "https://x.invalid/b": [httpx.Response(200, text="ok")],
    }
    cliente, pedidos = _cliente(tmp_path, rotas, esperas)
    with cliente:
        resposta = cliente.obter("https://x.invalid/a")
    assert resposta.text == "ok"
    assert [p.url.path for p in pedidos] == ["/robots.txt", "/a", "/b"]
    assert len(esperas) == 2


def test_post_redirecionado_por_303_vira_get(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/p": [httpx.Response(303, headers={"Location": "/r"})],
        "https://x.invalid/r": [httpx.Response(200, text="ok")],
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente:
        assert cliente.postar("https://x.invalid/p", {"a": "b"}).text == "ok"
    assert [(p.method, p.url.path) for p in pedidos[1:]] == [("POST", "/p"), ("GET", "/r")]


def test_redirecionamentos_demais_falham(tmp_path: Path) -> None:
    rotas = {"https://x.invalid/a": [httpx.Response(302, headers={"Location": "/a"})]}
    cliente, _ = _cliente(tmp_path, rotas, [])
    with cliente, pytest.raises(FalhaDeAcesso, match="redirecionamentos"):
        cliente.obter("https://x.invalid/a")


def test_robots_redirecionado_e_seguido(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/robots.txt": [
            httpx.Response(301, headers={"Location": "https://x.invalid/r.txt"})
        ],
        "https://x.invalid/r.txt": [httpx.Response(200, text="User-agent: *\nDisallow: /")],
    }
    cliente, _ = _cliente(tmp_path, rotas, [])
    with cliente, pytest.raises(AcessoProibido):
        cliente.obter("https://x.invalid/a")


def test_202_sem_corpo_e_desafio(tmp_path: Path) -> None:
    rotas = {"https://x.invalid/a": [httpx.Response(202, content=b"")]}
    cliente, _ = _cliente(tmp_path, rotas, [])
    with cliente, pytest.raises(AcessoBloqueado, match="HTTP 202"):
        cliente.obter("https://x.invalid/a")


def test_cabecalho_do_aws_waf_e_desafio(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/a": [
            httpx.Response(405, text="x", headers={"x-amzn-waf-action": "captcha"})
        ]
    }
    cliente, _ = _cliente(tmp_path, rotas, [])
    with cliente, pytest.raises(AcessoBloqueado):
        cliente.obter("https://x.invalid/a")


def test_202_com_corpo_nao_e_desafio(tmp_path: Path) -> None:
    rotas = {"https://x.invalid/a": [httpx.Response(202, text="aceito")]}
    cliente, _ = _cliente(tmp_path, rotas, [])
    with cliente:
        assert cliente.obter("https://x.invalid/a").text == "aceito"


def test_robots_com_desafio_bloqueia_o_dominio_sem_pedir_a_pagina(tmp_path: Path) -> None:
    rotas = {
        "https://x.invalid/robots.txt": [httpx.Response(202, content=b"")],
        "https://x.invalid/a": [httpx.Response(200, text="não deveria ser lido")],
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente:
        for _ in range(2):
            with pytest.raises(AcessoBloqueado, match="robots.txt"):
                cliente.obter("https://x.invalid/a")
    assert [p.url.path for p in pedidos] == ["/robots.txt"]


def test_intervalo_proprio_do_dominio(tmp_path: Path) -> None:
    esperas: list[float] = []
    config = Config(
        tmp_path,
        "robo@exemplo.invalid",
        2.0,
        5.0,
        1,
        "INFO",
        intervalo_por_dominio={"lento.invalid": (10.0, 15.0)},
    )
    cliente = ClienteHttp(
        config,
        transporte=httpx.MockTransport(lambda _: httpx.Response(200, text="ok")),
        dormir=esperas.append,
        relogio=lambda: 0.0,
    )
    with cliente:
        cliente.obter("https://lento.invalid/a")
        cliente.obter("https://rapido.invalid/a")
        cliente.obter("https://rapido.invalid/b")
    assert len(esperas) == 3
    assert 10.0 <= esperas[0] <= 15.0
    assert all(2.0 <= e <= 5.0 for e in esperas[1:])


def test_contexto_tls_verifica_sempre() -> None:
    import ssl

    from claw_precedentes.coleta.http import contexto_tls

    contexto = contexto_tls()
    assert contexto.verify_mode == ssl.CERT_REQUIRED
    assert contexto.check_hostname is True


def test_postar_json_respeita_robots_e_envia_json(tmp_path: Path) -> None:
    import json

    rotas = {
        "https://x.invalid/robots.txt": [httpx.Response(200, text="User-agent: *\nDisallow: /p")],
        "https://x.invalid/api": [httpx.Response(200, json={"ok": True})],
    }
    cliente, pedidos = _cliente(tmp_path, rotas, [])
    with cliente:
        resposta = cliente.postar_json("https://x.invalid/api", {"filtro": {"a": 1}})
        with pytest.raises(AcessoProibido):
            cliente.postar_json("https://x.invalid/p", {})
    assert resposta.json() == {"ok": True}
    assert json.loads(pedidos[1].content) == {"filtro": {"a": 1}}
    assert pedidos[1].headers["content-type"] == "application/json"
