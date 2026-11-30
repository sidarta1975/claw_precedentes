import pytest

from claw_precedentes.extracao_pdf import PdfSemTexto, textos_das_paginas, versao_pypdf
from tests.fixtures.stj_sumulas_pdf.gerador import carregar_paginas, gerar_pdf


def test_texto_de_cada_pagina_sem_ajuste() -> None:
    paginas = carregar_paginas()
    textos = textos_das_paginas(gerar_pdf(paginas))
    assert textos == ["\n".join(linhas) for linhas in paginas]
    assert "com  espaço duplo & símbolo," in textos[0]


def test_pagina_sem_texto() -> None:
    with pytest.raises(PdfSemTexto, match="página 2"):
        textos_das_paginas(gerar_pdf([["texto"], []]))


def test_versao_registrada() -> None:
    assert versao_pypdf() == "7.2.0"
