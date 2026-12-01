from pathlib import Path

import pytest

from claw_precedentes import __version__, cli
from claw_precedentes.cli import main
from claw_precedentes.coleta.http import AcessoBloqueado, AcessoProibido, FalhaDeAcesso


def test_versao(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["versao"]) == 0
    saida = capsys.readouterr().out
    assert __version__ in saida
    assert "pasta de dados" in saida


def test_sem_comando_falha() -> None:
    with pytest.raises(SystemExit):
        main([])


@pytest.mark.parametrize(
    ("erro", "trecho"),
    [
        (AcessoProibido("https://x.invalid/api/a"), "robots.txt do site proíbe"),
        (AcessoBloqueado("https://x.invalid/a (HTTP 403, desafio anti-robô)"), "bloqueia"),
        (FalhaDeAcesso("https://x.invalid/a: HTTP 404"), "não respondeu como esperado"),
    ],
)
def test_fonte_pulada_mensagem_curta(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    erro: Exception,
    trecho: str,
) -> None:
    def falhar(_: object) -> int:
        raise erro

    monkeypatch.setattr(cli, "_executar_coleta_stj", falhar)
    assert main(["coletar", "stj-precedentes-qualificados"]) == 2
    saida = capsys.readouterr()
    assert saida.out == ""
    assert saida.err.startswith("STJ pulado: ")
    assert trecho in saida.err
    assert "Traceback" not in saida.err
    assert len(saida.err.splitlines()) == 1


def test_coleta_suspensa_tem_mensagem(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from claw_precedentes import cli, registro

    def suspender(args: object) -> int:
        raise registro.ColetaSuspensa("estrutura mudou e os itens caíram de 10 para 2")

    monkeypatch.setattr(cli, "_executar_coleta_stf", suspender)
    assert cli.main(["coletar", "trf4-sumulas"]) == cli.SAIDA_FONTE_PULADA
    assert "coleta suspensa (brief 027)" in capsys.readouterr().err


def test_coletar_todas_isola_falhas(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import json

    from claw_precedentes import cli
    from claw_precedentes.config import Config

    chamadas: list[list[str]] = []
    principal = cli.main

    def falso_main(argv: list[str] | None = None) -> int:
        if argv and argv[:2] == ["coletar", "todas"]:
            return principal(argv)
        chamadas.append(list(argv or []))
        if argv == ["coletar", "quebra"]:
            raise RuntimeError("fonte simulada com falha")
        if argv == ["coletar", "sai"]:
            raise SystemExit(2)
        return 0

    monkeypatch.setattr(cli, "ORDEM_TODAS", ("a", "quebra", "sai", "pangea:TRT9:SUM", "b"))
    monkeypatch.setattr(cli, "main", falso_main)
    monkeypatch.setattr(
        cli, "carregar_config", lambda: Config(tmp_path, "robo@exemplo.invalid", 0, 0, 1, "INFO")
    )
    monkeypatch.setattr(cli, "configurar_log", lambda config: None)
    assert principal(["coletar", "todas"]) == 0
    assert chamadas == [
        ["coletar", "a"],
        ["coletar", "quebra"],
        ["coletar", "sai"],
        ["coletar-pangea", "TRT9", "SUM"],
        ["coletar", "b"],
    ]
    relatorio = next((tmp_path / "relatorios").glob("coletar_todas_*.json"))
    dados = json.loads(relatorio.read_text(encoding="utf-8"))
    assert [f["codigo"] for f in dados["fontes"]] == [0, 1, 1, 0, 0]
    assert "fonte simulada com falha" in dados["fontes"][1]["erro"]
    assert "SystemExit" in dados["fontes"][2]["erro"]
    assert dados["inicio"] <= dados["fim"]
    assert "tst-repetitivos" in dados["fora"]
    assert "quebra: código 1" in capsys.readouterr().out


def test_modelo_launchd_sem_caminho_absoluto() -> None:
    import plistlib

    raiz = Path(__file__).parents[1]
    texto = (raiz / "config" / "launchd" / "com.claw_precedentes.coleta.plist.exemplo").read_bytes()
    dados = plistlib.loads(texto)
    assert dados["StartCalendarInterval"] == {"Weekday": 0, "Hour": 3, "Minute": 0}
    assert dados["ProgramArguments"][1] == "__PROJETO__/scripts/coleta_semanal.sh"
    assert b"__PROJETO__" in texto and b"__UV_DIR__" in texto
    script = (raiz / "scripts" / "coleta_semanal.sh").read_text(encoding="utf-8")
    assert "coletar todas" in script and "copia-seguranca" in script
