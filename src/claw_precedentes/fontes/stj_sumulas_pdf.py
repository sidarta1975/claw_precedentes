"""Fonte: súmulas do STJ pelo PDF oficial de enunciados (``VerbetesSTJ.pdf``).

Regra fixa de texto (``pdf_pypdf_v1``): texto de cada página pelo ``pypdf``; tira-se
só o rodapé ``scon.stj.jus.br/SCON/sumstj/<página>`` (presente em todas as páginas);
páginas juntadas com ``\\n``; o enunciado vai da linha seguinte ao rótulo
``●SÚMULA <n> … VEJA MAIS`` até o primeiro parêntese de órgão julgador, sem os
espaços e quebras de linha que o separam desse parêntese. Nada mais é alterado.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_pdf import textos_das_paginas, versao_pypdf
from claw_precedentes.identificador import formar
from claw_precedentes.registro import Enunciado, registrar_rejeicao, registrar_versao

log = logging.getLogger(__name__)

FONTE_ID = "stj-sumulas-pdf"
TRIBUNAL = "STJ"
ESPECIE = "SUMULA"
MODULO = "coleta"
URL_PDF = (
    "https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/"
    "VerbetesSTJ.pdf"
)
METODO_TEXTO = "pdf_pypdf_v1"
TEXTO_TIPO = "ENUNCIADO"
SITUACAO_SEM_MARCA = "Em vigor (PDF de enunciados)"
EXPLICACAO_SALTO = "não aparece no PDF de enunciados"

_RODAPE = re.compile(r"(?:\A|\n)scon\.stj\.jus\.br/SCON/sumstj/ (\d+)\Z")
_ROTULO = re.compile(r"^●SÚMULA (\d+)(?: \((SÚMULA [A-ZÀ-Ý]+)\))? VEJA MAIS$", re.M)
_INICIO_DE_ROTULO = re.compile(r"^●", re.M)
_ORGAOS = r"CORTE\s+ESPECIAL|PRIMEIRA\s+SEÇÃO|SEGUNDA\s+SEÇÃO|TERCEIRA\s+SEÇÃO"
_PARENTESES = re.compile(r"\((?:SÚMULA\s+\d+,\s+)?(?P<orgao>" + _ORGAOS + r"),")
_JULGADO = re.compile(r"\s*julgado\s+em\s+(?P<data>[^,]*),\s*(?P<publicacao>.*)\Z", re.S)
_SEPARADOR = " \n"


class FonteInvalida(RuntimeError):
    """O PDF não tem a diagramação esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ItemSumula:
    """Uma súmula como aparece no PDF, com os valores literais."""

    numero: str
    rotulo: str
    marca: str | None
    enunciado: str
    parenteses: str
    orgao: str
    julgado_em: str | None
    publicacao: str
    texto_apos: str
    pagina: int
    bruto: str


@dataclass(frozen=True)
class RejeicaoItem:
    """Item não gravado: tipo do evento, número da súmula, motivo e trecho bruto."""

    tipo_evento: str
    numero: int
    motivo: str
    bruto: str
    dados: dict[str, Any] = field(default_factory=dict)


def _impressao(texto: str) -> str:
    return "sha256:" + hashlib.sha256(texto.encode("utf-8")).hexdigest()


def remover_rodapes(paginas: list[str]) -> list[str]:
    """Tira de cada página a última linha ``scon.stj.jus.br/SCON/sumstj/<página>``."""
    limpas: list[str] = []
    for numero, texto in enumerate(paginas, start=1):
        achado = _RODAPE.search(texto)
        if achado is None or int(achado.group(1)) != numero:
            raise FonteInvalida(f"página {numero} sem o rodapé esperado")
        limpas.append(texto[: achado.start()])
    return limpas


def _juntar(paginas: list[str]) -> tuple[str, list[int]]:
    inicios: list[int] = []
    posicao = 0
    for texto in paginas:
        inicios.append(posicao)
        posicao += len(texto) + 1
    return "\n".join(paginas), inicios


def _pagina_de(inicios: list[int], deslocamento: int) -> int:
    return max(i for i, inicio in enumerate(inicios) if inicio <= deslocamento) + 1


def _ler_item(numero: str, rotulo: str, marca: str | None, bruto: str, pagina: int) -> ItemSumula:
    corpo = bruto[len(rotulo) + 1 :]
    achado = _PARENTESES.search(corpo)
    if achado is None:
        raise ValueError("sem parêntese de órgão julgador")
    fecha = corpo.find(")", achado.end())
    if fecha < 0:
        raise ValueError("parêntese de órgão julgador sem fechamento")
    enunciado = corpo[: achado.start()].rstrip(_SEPARADOR)
    if not enunciado:
        raise ValueError("enunciado vazio")
    parenteses = corpo[achado.start() : fecha + 1]
    resto = corpo[achado.end() : fecha]
    julgado = _JULGADO.fullmatch(resto)
    return ItemSumula(
        numero=numero,
        rotulo=rotulo,
        marca=marca,
        enunciado=enunciado,
        parenteses=parenteses,
        orgao=achado.group("orgao"),
        julgado_em=julgado.group("data") if julgado else None,
        publicacao=julgado.group("publicacao") if julgado else resto.lstrip(),
        texto_apos=corpo[fecha + 1 :],
        pagina=pagina,
        bruto=bruto,
    )


def ler_itens(paginas: list[str]) -> tuple[list[ItemSumula], list[RejeicaoItem], str]:
    """Itens do PDF (páginas já sem rodapé), rejeições e texto antes do primeiro rótulo."""
    texto, inicios = _juntar(paginas)
    rotulos = list(_ROTULO.finditer(texto))
    if len(rotulos) != len(_INICIO_DE_ROTULO.findall(texto)):
        raise FonteInvalida("linha iniciada por ● fora do padrão de rótulo")
    if not rotulos:
        raise FonteInvalida("nenhum rótulo de súmula no PDF")
    itens: list[ItemSumula] = []
    rejeicoes: list[RejeicaoItem] = []
    for atual, seguinte in zip(rotulos, [*rotulos[1:], None], strict=True):
        fim = seguinte.start() if seguinte is not None else len(texto)
        bruto = texto[atual.start() : fim]
        if seguinte is not None:
            bruto = bruto[:-1] if bruto.endswith("\n") else bruto
        try:
            itens.append(
                _ler_item(
                    atual.group(1),
                    atual.group(0),
                    atual.group(2),
                    bruto,
                    _pagina_de(inicios, atual.start()),
                )
            )
        except ValueError as erro:
            rejeicoes.append(RejeicaoItem("QUEBRA_COLETA", int(atual.group(1)), str(erro), bruto))
    return itens, rejeicoes, texto[: rotulos[0].start()]


def situacao_de(item: ItemSumula) -> str:
    """Literal de situação: a marca do rótulo ou ``Em vigor (PDF de enunciados)``."""
    return item.marca if item.marca is not None else SITUACAO_SEM_MARCA


def _campos(item: ItemSumula) -> dict[str, Any]:
    return {
        "rotulo": item.rotulo,
        "marca": item.marca,
        "parenteses": item.parenteses,
        "orgao": item.orgao,
        "julgado em": item.julgado_em,
        "publicacao": item.publicacao,
        "texto_apos_parenteses": item.texto_apos,
        "pagina": item.pagina,
        "metodo_texto": METODO_TEXTO,
        "versao_pypdf": versao_pypdf(),
    }


def registrar_saltos(conexao: sqlite3.Connection, numeros: set[int], data: str) -> list[int]:
    """Grava em ``salto_numeracao`` os números ausentes entre 1 e o maior lido, sem repetir."""
    if not numeros:
        return []
    novos: list[int] = []
    for numero in range(1, max(numeros) + 1):
        if numero in numeros:
            continue
        existente = conexao.execute(
            "SELECT 1 FROM salto_numeracao WHERE court_name = ? AND especie = ?"
            " AND orgao IS NULL AND numero = ? AND explicacao LIKE ? LIMIT 1",
            (TRIBUNAL, ESPECIE, str(numero), EXPLICACAO_SALTO + " em %"),
        ).fetchone()
        if existente is not None:
            continue
        conexao.execute(
            "INSERT INTO salto_numeracao (criado_em, ferramenta, court_name, especie, orgao,"
            " numero, explicacao) VALUES (?, ?, ?, ?, NULL, ?, ?)",
            (
                agora_utc(),
                "fontes.stj_sumulas_pdf",
                TRIBUNAL,
                ESPECIE,
                str(numero),
                f"{EXPLICACAO_SALTO} em {data}",
            ),
        )
        novos.append(numero)
    return novos


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"pdf": URL_PDF})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.stj_sumulas_pdf",
            FONTE_ID,
            TRIBUNAL,
            "STJ — súmulas pelo PDF oficial de enunciados (VerbetesSTJ.pdf)",
            "PDF",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _baixar(cliente: ClienteHttp) -> httpx.Response:
    resposta = cliente.obter(URL_PDF)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PDF}: HTTP {resposta.status_code}")
    return resposta


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta completa das súmulas do PDF. Devolve contagens e listas para o relatório."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    erros: list[dict[str, Any]] = []
    try:
        resposta = _baixar(cliente)
        captura = guardar(conexao, pasta_dados, FONTE_ID, URL_PDF, resposta, exec_id)
        paginas = remover_rodapes(textos_das_paginas(captura.conteudo))
        itens, rejeicoes, antes = ler_itens(paginas)
        vistos: dict[str, int] = {}
        for item in itens:
            contagens["itens_lidos"] += 1
            if item.numero in vistos:
                rejeicoes.append(
                    RejeicaoItem(
                        "DUPLICIDADE",
                        int(item.numero),
                        f"súmula repetida no PDF: {item.numero}",
                        item.bruto,
                        {"pagina_mantida": vistos[item.numero], "pagina": item.pagina},
                    )
                )
                continue
            vistos[item.numero] = item.pagina
            situacao = situacao_de(item)
            situacoes[situacao] += 1
            external_id = formar(TRIBUNAL, ESPECIE, item.numero)
            resultado = registrar_versao(
                conexao,
                pasta_dados,
                Enunciado(
                    external_id, TRIBUNAL, ESPECIE, None, external_id.rsplit(":", 1)[1], FONTE_ID
                ),
                item.enunciado,
                TEXTO_TIPO,
                _campos(item),
                captura.id,
                exec_id,
                situacao=situacao,
            )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        for rejeicao in rejeicoes:
            contagens["itens_com_erro"] += 1
            erros.append({"sumula": rejeicao.numero, "motivo": rejeicao.motivo})
            if registrar_rejeicao(
                conexao,
                rejeicao.tipo_evento,
                {
                    "motivo": rejeicao.motivo,
                    "url": URL_PDF,
                    "item": rejeicao.bruto,
                    **rejeicao.dados,
                },
                exec_id,
                fonte_id=FONTE_ID,
                posicao=rejeicao.numero,
                impressao_item=_impressao(rejeicao.bruto),
                captura_id=captura.id,
            ):
                contagens["eventos_erro_novos"] += 1
        numeros = {int(n) for n in vistos} | {r.numero for r in rejeicoes}
        saltos = registrar_saltos(conexao, numeros, (hoje or date.today()).isoformat())
        contagens["saltos_novos"] = len(saltos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    contagens["sumulas_lidas"] = len(vistos)
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_PDF,
        "sha256": captura.sha256,
        "paginas": len(paginas),
        "versao_pypdf": versao_pypdf(),
        "metodo_texto": METODO_TEXTO,
        "maior_numero": max(numeros) if numeros else None,
        "texto_antes_do_primeiro_rotulo": antes,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
        "erros": erros,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Baixa e lê o PDF, sem gravar nada no banco: estrutura, total, marcas e 3 itens."""
    resposta = _baixar(cliente)
    paginas = remover_rodapes(textos_das_paginas(resposta.content))
    itens, rejeicoes, antes = ler_itens(paginas)
    numeros = {int(i.numero) for i in itens} | {r.numero for r in rejeicoes}
    maior = max(numeros) if numeros else 0
    return {
        "url": URL_PDF,
        "bytes": len(resposta.content),
        "sha256": "sha256:" + hashlib.sha256(resposta.content).hexdigest(),
        "paginas": len(paginas),
        "versao_pypdf": versao_pypdf(),
        "itens": len(itens),
        "numeros_distintos": len(numeros),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "marcas": dict(Counter(situacao_de(i) for i in itens)),
        "rejeicoes": [{"sumula": r.numero, "motivo": r.motivo} for r in rejeicoes],
        "texto_antes_do_primeiro_rotulo": antes,
        "exemplos": [
            {
                "numero": i.numero,
                "pagina": i.pagina,
                "enunciado": i.enunciado,
                "parenteses": i.parenteses,
            }
            for i in itens[:3]
        ],
    }
