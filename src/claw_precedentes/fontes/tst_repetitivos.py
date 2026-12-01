"""Fonte: IRR, IAC e IRDR do TST, pelas tabelas oficiais da Secretaria de Gestão de Precedentes.

- **IRR:** texto da coluna "Tese/Questão Jurídica" da "Tabela Completa". Tema que está
  também na página "Precedentes Vinculantes" é ``TESE`` com situação
  ``Precedente vinculante (lista oficial do TST)``; os demais são ``QUESTAO`` com
  situação ``Tema afetado (tabela completa do TST)``.
- **IAC e IRDR:** mesma estrutura de tabela. Tipo de texto e situação vêm do literal de
  "Último Movimento" por tabela fixa (``MOVIMENTOS``); literal fora dela é
  ``QUEBRA_COLETA``. Célula de tese só com ``(Incidente inadmitido)`` é enunciado sem texto
  com essa situação.

Texto por ``html_v1`` com corte só das pontas; as outras colunas vão para
``campos_fonte_json``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from collections import Counter
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

FONTE_ID = "tst-repetitivos"
TRIBUNAL = "TST"
MODULO = "coleta"
URL_IRR = "https://www.tst.jus.br/nugep-sp/recursos-repetitivos/tabela-completa"
URL_VINCULANTES = "https://www.tst.jus.br/nugep-sp/recursos-repetitivos/precedentes-vinculantes"
URL_IAC = "https://www.tst.jus.br/web/guest/nugep-sp/incidente-assuncao-competencia"
URL_IRDR = "https://www.tst.jus.br/web/guest/nugep-sp/resolucao-demandas-repetitivas"
SITUACAO_VINCULANTE = "Precedente vinculante (lista oficial do TST)"
SITUACAO_AFETADO = "Tema afetado (tabela completa do TST)"
INADMITIDO = "(Incidente inadmitido)"
METODO_TEXTO = "html_v1+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
COLUNAS_FIXAS = (
    "Tema",
    "Representativos(s) da Controvérsia",
    "Tese/Questão Jurídica",
    "Último Movimento",
)
MOVIMENTOS: dict[str, str] = {
    "Transitado em Julgado": "TESE",
    "Acórdão Publicado RE Pendente": "TESE",
    (
        "Acórdão de Afetação Publicado Decisão de Afetação do Relator publicada em 11/11/2026"
        " (Art. 298, §2°, c/c Art. 284 do RITST)"
    ): "QUESTAO",
    (
        "Concluso ao Relator em 29/8/2024 Despacho do Relator de 29/8/2024 (art. 982 do CPC)"
        " Acórdão publicado - EDs pendentes Incluído na sessão do Tribunal Pleno de 27/5/2026"
        " Tese de julgamento suspensa na sessão do Tribunal Pleno de 27/05/2026"
        " Certidão de Julgamento 27/5/2026"
    ): "TESE",
    "Concluso ao Relator em 26/3/2024 Despacho do Relator de 22/4/2024 (art. 982 do CPC)": (
        "QUESTAO"
    ),
}
"""Literal de "Último Movimento" (espaços juntados) → tipo de texto, para IAC e IRDR."""


class FonteInvalida(RuntimeError):
    """A tabela não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class Linha:
    """Linha da tabela: número literal, células em HTML por coluna e link do tema."""

    numero: str
    celulas: dict[str, str]
    link: str | None

    def texto(self, coluna: str) -> str:
        """Célula pela regra ``html_v1``, com corte só das pontas."""
        return aparar_pontas(texto_html_v1(self.celulas.get(coluna, "")))

    def rotulo(self, coluna: str) -> str:
        """Célula com espaços juntados (para literais de rótulo e situação)."""
        return " ".join(texto_html_v1(self.celulas.get(coluna, "")).split())


@dataclass(frozen=True)
class Tabela:
    """Configuração de cada tabela (IRR, IAC, IRDR)."""

    especie: str
    url: str
    nome: str


TABELAS = (
    Tabela("TEMA_REPETITIVO", URL_IRR, "tabela completa de IRR do TST"),
    Tabela("IAC", URL_IAC, "tabela de IAC do TST"),
    Tabela("IRDR", URL_IRDR, "tabela de IRDR do TST"),
)


class _Tabela(HTMLParser):
    """Células (HTML interno) da tabela ``#tabelaProcessos``."""

    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonte = fonte
        self._inicios = [0]
        for i, c in enumerate(fonte):
            if c == "\n":
                self._inicios.append(i + 1)
        self.tabelas = 0
        self._dentro = 0
        self._celula: int | None = None
        self.linhas: list[list[str]] = []

    def _posicao(self) -> int:
        linha, coluna = self.getpos()
        return self._inicios[linha - 1] + coluna

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            if self._dentro:
                raise FonteInvalida("tabela dentro da tabela de processos")
            if dict(attrs).get("id") == "tabelaProcessos":
                self.tabelas += 1
                self._dentro = 1
            return
        if not self._dentro:
            return
        if tag == "tr":
            self.linhas.append([])
        elif tag in ("td", "th") and self.linhas:
            self._celula = self._posicao() + len(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        if not self._dentro:
            return
        if tag == "table":
            self._dentro = 0
        elif tag in ("td", "th") and self._celula is not None and self.linhas:
            self.linhas[-1].append(self._fonte[self._celula : self._posicao()])
            self._celula = None


class _Link(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a" and self.href is None:
            self.href = dict(attrs).get("href")


def ler_tabela(html: str, url: str) -> list[Linha]:
    """Linhas da tabela ``#tabelaProcessos``; o cabeçalho precisa ter as colunas fixas."""
    leitor = _Tabela(html)
    leitor.feed(html)
    leitor.close()
    if leitor.tabelas != 1:
        raise FonteInvalida(f"esperada 1 tabela #tabelaProcessos, achadas {leitor.tabelas}")
    linhas = [celulas for celulas in leitor.linhas if celulas]
    if not linhas:
        raise FonteInvalida("tabela sem linhas")
    cabecalho = [" ".join(texto_html_v1(c).split()) for c in linhas[0]]
    if tuple(cabecalho[: len(COLUNAS_FIXAS)]) != COLUNAS_FIXAS:
        raise FonteInvalida(f"colunas fora do padrão: {cabecalho}")
    resultado: list[Linha] = []
    for celulas in linhas[1:]:
        textos = [" ".join(texto_html_v1(c).split()) for c in celulas]
        if not any(textos):
            continue
        if len(celulas) != len(cabecalho):
            raise FonteInvalida(f"linha com {len(celulas)} células, esperadas {len(cabecalho)}")
        link = _Link()
        link.feed(celulas[0])
        href = urljoin(url, link.href) if link.href else None
        resultado.append(Linha(textos[0], dict(zip(cabecalho, celulas, strict=True)), href))
    return resultado


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps(
        {"irr": URL_IRR, "irr_vinculantes": URL_VINCULANTES, "iac": URL_IAC, "irdr": URL_IRDR}
    )
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tst_repetitivos",
            FONTE_ID,
            TRIBUNAL,
            "TST — IRR, IAC e IRDR (tabelas da Secretaria de Gestão de Precedentes)",
            "HTML",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def _impressao(linha: Linha) -> str:
    serial = json.dumps(linha.celulas, ensure_ascii=False, sort_keys=True)
    return "sha256:" + hashlib.sha256(serial.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Classificacao:
    """Tipo de texto, situação literal e texto de uma linha (ou motivo de erro)."""

    texto_tipo: str | None
    situacao: str | None
    texto: str
    motivo: str | None = None


def classificar(tabela: Tabela, linha: Linha, vinculantes: set[str]) -> Classificacao:
    """Tipo de texto e situação da linha pela regra da tabela."""
    texto = linha.texto("Tese/Questão Jurídica")
    if tabela.especie == "TEMA_REPETITIVO":
        if linha.numero in vinculantes:
            return Classificacao("TESE", SITUACAO_VINCULANTE, texto)
        return Classificacao("QUESTAO", SITUACAO_AFETADO, texto)
    if " ".join(texto.split()) == INADMITIDO:
        return Classificacao(None, INADMITIDO, "")
    movimento = linha.rotulo("Último Movimento")
    if movimento not in MOVIMENTOS:
        return Classificacao(None, None, texto, f"Último Movimento fora da tabela: {movimento}")
    return Classificacao(MOVIMENTOS[movimento], movimento, texto)


def _campos(
    linha: Linha, tabela: Tabela, texto_vinculantes: str | None, movimento: str
) -> dict[str, Any]:
    outras = {
        coluna: linha.rotulo(coluna)
        for coluna in linha.celulas
        if coluna not in ("Tema", "Tese/Questão Jurídica")
    }
    return {
        **outras,
        "Último Movimento": movimento,
        "tema": linha.numero,
        "url_tema": linha.link,
        "tabela": tabela.url,
        "texto_em_precedentes_vinculantes": texto_vinculantes,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta IRR (tabela completa + precedentes vinculantes), IAC e IRDR."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    por_especie: dict[str, dict[str, Any]] = {}
    erros: list[dict[str, Any]] = []
    saltos: dict[str, list[int]] = {}
    try:
        lidas: dict[str, tuple[list[Linha], int]] = {}
        for tabela in TABELAS:
            resposta = _obter(cliente, tabela.url)
            captura = guardar(conexao, pasta_dados, FONTE_ID, tabela.url, resposta, exec_id)
            lidas[tabela.especie] = (ler_tabela(resposta.text, tabela.url), captura.id)
            registro.conferir_estrutura(
                conexao,
                FONTE_ID,
                exec_id,
                {f"coluna:{c}" for linha in lidas[tabela.especie][0] for c in linha.celulas},
                len(lidas[tabela.especie][0]),
                captura.id,
                parte=tabela.especie,
            )
        resposta = _obter(cliente, URL_VINCULANTES)
        guardar(conexao, pasta_dados, FONTE_ID, URL_VINCULANTES, resposta, exec_id)
        conexao.commit()
        linhas_vinculantes = ler_tabela(resposta.text, URL_VINCULANTES)
        textos_vinculantes = {
            v.numero: v.texto("Tese/Questão Jurídica") for v in linhas_vinculantes
        }
        completa = {linha.numero for linha in lidas["TEMA_REPETITIVO"][0]}
        fora = sorted(set(textos_vinculantes) - completa)
        if fora:
            raise FonteInvalida(f"temas em Precedentes Vinculantes fora da tabela completa: {fora}")
        hoje_iso = (hoje or date.today()).isoformat()
        for tabela in TABELAS:
            linhas, captura_id = lidas[tabela.especie]
            numeros: set[int] = set()
            vistos: set[str] = set()
            for linha in linhas:
                contagens[f"lidos_{tabela.especie}"] += 1
                classe = classificar(tabela, linha, set(textos_vinculantes))
                tipo_evento = "QUEBRA_COLETA"
                motivo = classe.motivo
                if not linha.numero.isdigit():
                    motivo = f"número do tema não numérico: {linha.numero!r}"
                elif linha.numero in vistos:
                    tipo_evento = "DUPLICIDADE"
                    motivo = f"tema repetido: {linha.numero}"
                elif classe.texto_tipo is not None and not classe.texto:
                    motivo = "Tese/Questão Jurídica vazia"
                if linha.numero.isdigit():
                    numeros.add(int(linha.numero))
                vistos.add(linha.numero)
                if motivo is not None:
                    contagens["itens_com_erro"] += 1
                    erros.append(
                        {"especie": tabela.especie, "tema": linha.numero, "motivo": motivo}
                    )
                    if registro.registrar_rejeicao(
                        conexao,
                        tipo_evento,
                        {"motivo": motivo, "especie": tabela.especie, "celulas": linha.celulas},
                        exec_id,
                        fonte_id=FONTE_ID,
                        posicao=int(linha.numero) if linha.numero.isdigit() else 0,
                        impressao_item=_impressao(linha),
                        captura_id=captura_id,
                    ):
                        contagens["eventos_erro_novos"] += 1
                    continue
                assert classe.situacao is not None
                situacoes[classe.situacao] += 1
                external_id = formar(TRIBUNAL, tabela.especie, linha.numero)
                enunciado = registro.Enunciado(
                    external_id,
                    TRIBUNAL,
                    tabela.especie,
                    None,
                    external_id.rsplit(":", 1)[1],
                    FONTE_ID,
                )
                if classe.texto_tipo is None:
                    contagens["sem_texto"] += 1
                    resultado = registro.registrar_sem_texto(
                        conexao, enunciado, captura_id, exec_id, situacao=classe.situacao
                    )
                else:
                    vinculante = (
                        textos_vinculantes.get(linha.numero)
                        if tabela.especie == "TEMA_REPETITIVO"
                        else None
                    )
                    divergente = (
                        vinculante
                        if vinculante is not None
                        and " ".join(vinculante.split()) != " ".join(classe.texto.split())
                        else None
                    )
                    if divergente is not None:
                        contagens["textos_divergentes"] += 1
                    resultado = registro.registrar_versao(
                        conexao,
                        pasta_dados,
                        enunciado,
                        classe.texto,
                        classe.texto_tipo,
                        _campos(linha, tabela, divergente, linha.rotulo("Último Movimento")),
                        captura_id,
                        exec_id,
                        situacao=classe.situacao,
                    )
                    contagens[f"{classe.texto_tipo.lower()}_{tabela.especie}"] += 1
                contagens["enunciados_novos"] += int(resultado.novo_enunciado)
                contagens["versoes_novas"] += int(resultado.nova_versao)
                contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
            novos = registro.registrar_saltos(
                conexao,
                TRIBUNAL,
                tabela.especie,
                numeros,
                f"não aparece na {tabela.nome}",
                hoje_iso,
                "fontes.tst_repetitivos",
            )
            contagens["saltos_novos"] += len(novos)
            saltos[tabela.especie] = novos
            por_especie[tabela.especie] = {
                "lidos": len(linhas),
                "maior_numero": max(numeros) if numeros else None,
                "ausentes": [n for n in range(1, max(numeros, default=0) + 1) if n not in numeros],
            }
        por_especie["TEMA_REPETITIVO"]["em_precedentes_vinculantes"] = len(textos_vinculantes)
        contagens["temas_lidos"] = sum(v["lidos"] for v in por_especie.values())
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    maiores = [v["maior_numero"] for v in por_especie.values() if v["maior_numero"] is not None]
    return {
        "execucao_id": exec_id,
        "url": URL_IRR,
        "maior_numero": max(maiores) if maiores else None,
        "contagens": dict(contagens),
        "por_especie": por_especie,
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
        "erros": erros,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê as quatro páginas sem gravar: totais, classificação e exemplos."""
    vinculantes = {
        v.numero for v in ler_tabela(_obter(cliente, URL_VINCULANTES).text, URL_VINCULANTES)
    }
    relatorio: dict[str, Any] = {"em_precedentes_vinculantes": len(vinculantes)}
    for tabela in TABELAS:
        linhas = ler_tabela(_obter(cliente, tabela.url).text, tabela.url)
        classes = [classificar(tabela, linha, vinculantes) for linha in linhas]
        numeros = {int(linha.numero) for linha in linhas if linha.numero.isdigit()}
        maior = max(numeros, default=0)
        relatorio[tabela.especie] = {
            "url": tabela.url,
            "linhas": len(linhas),
            "maior_numero": maior or None,
            "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
            "tipos": dict(Counter(str(c.texto_tipo) for c in classes)),
            "erros": [
                (linha.numero, c.motivo)
                for linha, c in zip(linhas, classes, strict=True)
                if c.motivo
            ],
            "exemplos": [
                {"tema": linha.numero, "tipo": c.texto_tipo, "texto": c.texto[:300]}
                for linha, c in list(zip(linhas, classes, strict=True))[:3]
            ],
        }
    return relatorio
