from claw_precedentes.fontes import tjsp_turma_uniformizacao as tu


def test_regra_tjsp_tu_v1() -> None:
    paginas = [
        "Apresentação inventada.\nSÚMULA Nº 1 - Texto inventado um\n(MV).\n"
        "PRECEDENTES\n0000001 01.01.2013",
        "SÚMULA Nº 2 - Nova redação. (DJE inventado)\n \nNova redação: “Texto novo dois\n"
        "SÚMULA Nº 3 – Revogada (DJE inventado)\n- DISPONIBILIZADO NO DJE DE 01.01.2014",
    ]
    sumulas = tu.ler_pdf(paginas)
    assert [(s.numero, s.situacao, s.texto) for s in sumulas] == [
        (1, tu.SITUACAO_SEM_MARCA, "Texto inventado um\n(MV)."),
        (2, "Nova redação", "“Texto novo dois"),
        (3, "Revogada", ""),
    ]
    assert sumulas[1].bloco.startswith("Nova redação. (DJE inventado)")
