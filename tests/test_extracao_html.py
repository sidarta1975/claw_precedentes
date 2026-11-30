from claw_precedentes.extracao_html import aparar_pontas, secoes, texto_html_v1


def test_html_v1_so_etiquetas_entidades_e_br() -> None:
    fragmento = "<p>\n\tA &amp; B<br />C&nbsp;D <em>(x)</em>  fim</p><script>nada()</script>"
    assert texto_html_v1(fragmento) == "\n\tA & B\nC\xa0D (x)  fim"


def test_aparar_so_as_pontas() -> None:
    assert aparar_pontas("\n\t\xa0 meio  com\n quebra \xa0\n") == "meio  com\n quebra"


def test_secoes_em_ordem_e_aninhadas() -> None:
    html = (
        '<script>"<div class=\\"titulo\\">x</div>"</script>'
        '<div class="titulo">\n\tSúmula&nbsp;1\n</div><div class="parCOM"><div>\n\tum</div>'
        '<div>dois</div>\n</div><div class="parCOM">solto</div>'
        '<div class="titulo">Observação</div><div class="parCOM"><p>obs</p></div>'
    )
    lidas = secoes(html)
    assert [s.titulo for s in lidas] == ["Súmula\xa01", "Observação"]
    assert lidas[0].conteudo_html == "<div>\n\tum</div><div>dois</div>\n"
    assert lidas[1].conteudo_html == "<p>obs</p>"
