"""Fonte: súmulas do TJSP pelo PDF oficial (``SumulasTJSP.pdf``, Biblioteca do TJSP).

Não há página nem dado estruturado de súmulas; o portal só publica o PDF.

Regra de texto (``pdf_pypdf_v1``): texto de cada página pelo ``pypdf``. Cada súmula vai do
rótulo ``Súmula <n> :`` (ou ``Súmula <n> -``) até o próximo rótulo ou o fim da página; no PDF
nenhuma súmula atravessa página, e um trecho sem rótulo no começo de uma página que não seja
só o cabeçalho de página faz a coleta parar. Na última página, a linha final
"(Atualizada em …)" é a data do documento e vai para ``atualizacao_documento``. Corte só das
pontas; quebras de linha internas ficam como o ``pypdf`` as entrega.

Súmula cujo corpo começa por "REVOGADA" não tem texto: situação "REVOGADA" e a nota que a
segue vai para ``nota``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import aparar_pontas
from claw_precedentes.extracao_pdf import textos_das_paginas, versao_pypdf
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TJSP"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "tjsp-sumulas"
URL_PDF = "https://www.tjsp.jus.br/Download/Portal/Biblioteca/Biblioteca/Legislacao/SumulasTJSP.pdf"
SITUACAO_SEM_MARCA = "Sem marca de situação no PDF de súmulas do TJSP"
METODO_TEXTO = "pdf_pypdf_v1"
TEXTO_TIPO = "ENUNCIADO"
NOME_LISTA = "PDF de súmulas do TJSP"
DESCRICAO = "TJSP — súmulas pelo PDF oficial (SumulasTJSP.pdf)"

_ROTULO = re.compile(r"(?m)^[ \t]*Súmula\s+(\d+)\s*[:\-–][ \t]*")
_REVOGADA = re.compile(r"\A(REVOGADA)\b[ \t.]*")
_ATUALIZACAO = re.compile(r"\s*(\(Atualizada em [^()]*\))\s*\Z")
_CABECALHO = re.compile(
    r"\A\s*PODER JUDICIÁRIO\s+TRIBUNAL DE JUSTIÇA DO ESTADO DE SÃO PAULO\s+"
    r"Diretoria de Gestão do Conhecimento Judiciário\s+Serviço de Gestão de Legislação\s+"
    r"- \d+ -\s*"
)


class FonteInvalida(RuntimeError):
    """O PDF não tem a diagramação esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class SumulaPdf:
    """Súmula lida do PDF."""

    numero: int
    pagina: int
    rotulo: str
    texto: str
    situacao: str
    nota: str | None


@dataclass(frozen=True)
class LeituraPdf:
    """Súmulas na ordem do PDF e a data de atualização do documento."""

    sumulas: list[SumulaPdf]
    atualizacao: str | None


def ler_pdf(paginas: list[str]) -> LeituraPdf:
    """Lê as súmulas das páginas do PDF."""
    sumulas: list[SumulaPdf] = []
    atualizacao: str | None = None
    for indice, pagina in enumerate(paginas, start=1):
        rotulos = list(_ROTULO.finditer(pagina))
        antes = pagina[: rotulos[0].start()] if rotulos else pagina
        sem_cabecalho = _CABECALHO.sub("", antes, count=1)
        if indice > 1 and sem_cabecalho.strip() and rotulos:
            raise FonteInvalida(f"página {indice}: texto sem rótulo antes da primeira súmula")
        for posicao, rotulo in enumerate(rotulos):
            fim = rotulos[posicao + 1].start() if posicao + 1 < len(rotulos) else len(pagina)
            corpo = pagina[rotulo.end() : fim]
            if indice == len(paginas) and posicao == len(rotulos) - 1:
                final = _ATUALIZACAO.search(corpo)
                if final is not None:
                    atualizacao = final.group(1)
                    corpo = corpo[: final.start()]
            corpo = aparar_pontas(corpo)
            revogada = _REVOGADA.match(corpo)
            if revogada is not None:
                nota = aparar_pontas(corpo[revogada.end() :]) or None
                sumulas.append(
                    SumulaPdf(int(rotulo.group(1)), indice, rotulo.group(0), "", "REVOGADA", nota)
                )
                continue
            sumulas.append(
                SumulaPdf(
                    int(rotulo.group(1)),
                    indice,
                    rotulo.group(0),
                    corpo,
                    SITUACAO_SEM_MARCA,
                    None,
                )
            )
    if not sumulas:
        raise FonteInvalida("PDF sem nenhum rótulo 'Súmula <n>'")
    return LeituraPdf(sumulas, atualizacao)


def _obter(cliente: ClienteHttp) -> httpx.Response:
    resposta = cliente.obter(URL_PDF)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PDF}: HTTP {resposta.status_code}")
    return resposta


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
            "fontes.tjsp_sumulas",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "PDF",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def _impressao(*partes: str) -> str:
    return "sha256:" + hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def _campos(sumula: SumulaPdf, atualizacao: str | None) -> dict[str, Any]:
    return {
        "rotulo": sumula.rotulo.strip(),
        "pagina_pdf": sumula.pagina,
        "nota": sumula.nota,
        "atualizacao_documento": atualizacao,
        "url_pdf": URL_PDF,
        "metodo_texto": METODO_TEXTO,
        "versao_pypdf": versao_pypdf(),
    }


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas do PDF (um único pedido)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    try:
        resposta = _obter(cliente)
        captura = guardar(conexao, pasta_dados, FONTE_ID, URL_PDF, resposta, exec_id)
        conexao.commit()
        leitura = ler_pdf(textos_das_paginas(captura.conteudo))
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"pdf:rotulo-sumula"},
            len(leitura.sumulas),
            captura.id,
        )
        vistos: set[int] = set()
        for sumula in leitura.sumulas:
            if sumula.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"súmula repetida no PDF: {sumula.numero}", "texto": sumula.texto},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=sumula.numero,
                    impressao_item=_impressao(sumula.rotulo, sumula.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(sumula.numero)
            situacoes[sumula.situacao] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(sumula.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(sumula.numero), FONTE_ID
            )
            if sumula.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    sumula.texto,
                    TEXTO_TIPO,
                    _campos(sumula, leitura.atualizacao),
                    captura.id,
                    exec_id,
                    situacao=sumula.situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=sumula.situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            vistos,
            f"não aparece no {NOME_LISTA}",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["sumulas_lidas"] = len(vistos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_PDF,
        "maior_numero": max(vistos) if vistos else None,
        "atualizacao_documento": leitura.atualizacao,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê o PDF e mostra totais e três súmulas, sem gravar no banco."""
    leitura = ler_pdf(textos_das_paginas(_obter(cliente).content))
    numeros = {s.numero for s in leitura.sumulas}
    maior = max(numeros)
    return {
        "url": URL_PDF,
        "sumulas": len(leitura.sumulas),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "situacoes": dict(Counter(s.situacao for s in leitura.sumulas)),
        "atualizacao_documento": leitura.atualizacao,
        "exemplos": [
            {"numero": s.numero, "texto": s.texto, "situacao": s.situacao}
            for s in leitura.sumulas[:3]
        ],
    }
