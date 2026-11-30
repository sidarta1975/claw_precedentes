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
