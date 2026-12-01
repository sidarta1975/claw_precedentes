"""Fonte: súmulas da Turma de Uniformização dos Juizados Especiais do TJSP (PDF oficial).

Identificador ``TJSP:ENUNCIADO:TURMAUNIF:<n>`` (``ENUNCIADO`` de turma, numerado por órgão,
contrato 1.1). Fonte: ``/Download/JuizadosEspeciais/SumulasTurmaUniformizacao.pdf``, ligado
na página "Precedentes da Turma de Uniformização" do NUGEPNAC.

Regra própria (``pdf_pypdf_v1+tjsp_tu_v1``, opção c aprovada pelo dono em 2026-12-01):

- cada súmula começa numa linha ``SÚMULA Nº <n> -`` e vai até "PRECEDENTES", o próximo rótulo
  ou a primeira linha que começa por "- DISPONIBILIZADO";
- corpo que começa por "Revogada": sem texto, situação "Revogada";
- corpo que começa por "Nova redação.": situação "Nova redação"; o texto é o que vem depois
  de "Nova redação:";
- nos demais: o corpo inteiro, situação ``SITUACAO_SEM_MARCA``;
- corte só das pontas; o corpo inteiro, literal, vai para ``bloco``.
"""

from __future__ import annotations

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
ESPECIE = "ENUNCIADO"
ORGAO = "TURMAUNIF"
MODULO = "coleta"
FONTE_ID = "tjsp-turma-uniformizacao"
URL_PDF = "https://www.tjsp.jus.br/Download/JuizadosEspeciais/SumulasTurmaUniformizacao.pdf"
SITUACAO_SEM_MARCA = "Sem marca de situação no PDF da Turma de Uniformização do TJSP"
METODO_TEXTO = "pdf_pypdf_v1+tjsp_tu_v1"
DESCRICAO = "TJSP — súmulas da Turma de Uniformização dos Juizados Especiais (PDF oficial)"

_ROTULO = re.compile(r"(?m)^SÚMULA\s+Nº\s*(\d+)\s*[-–]\s*")
_FIM = re.compile(r"(?m)^\s*(?:PRECEDENTES\b|- DISPONIBILIZADO)")
_NOVA_REDACAO = re.compile(r"Nova redação:\s*")


class FonteInvalida(RuntimeError):
    """O PDF não tem a diagramação esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class Sumula:
    """Súmula da Turma lida do PDF."""

    numero: int
    situacao: str
    texto: str
    bloco: str


def ler_pdf(paginas: list[str]) -> list[Sumula]:
    """Súmulas do PDF pela regra ``tjsp_tu_v1``."""
    texto = "\n".join(paginas)
    rotulos = list(_ROTULO.finditer(texto))
    if not rotulos:
        raise FonteInvalida("PDF sem rótulo 'SÚMULA Nº <n> -'")
    sumulas: list[Sumula] = []
    for posicao, rotulo in enumerate(rotulos):
        fim = rotulos[posicao + 1].start() if posicao + 1 < len(rotulos) else len(texto)
        corpo = texto[rotulo.end() : fim]
        corte = _FIM.search(corpo)
        if corte is not None:
            corpo = corpo[: corte.start()]
        corpo = aparar_pontas(corpo)
        numero = int(rotulo.group(1))
        if corpo.startswith("Revogada"):
            sumulas.append(Sumula(numero, "Revogada", "", corpo))
        elif corpo.startswith("Nova redação."):
            achado = _NOVA_REDACAO.search(corpo, len("Nova redação."))
            if achado is None:
                raise FonteInvalida(f"súmula {numero}: 'Nova redação.' sem 'Nova redação:'")
            sumulas.append(
                Sumula(numero, "Nova redação", aparar_pontas(corpo[achado.end() :]), corpo)
            )
        else:
            sumulas.append(Sumula(numero, SITUACAO_SEM_MARCA, corpo, corpo))
    return sumulas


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
            "fontes.tjsp_turma_uniformizacao",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "PDF",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _obter(cliente: ClienteHttp) -> httpx.Response:
    resposta = cliente.obter(URL_PDF)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PDF}: HTTP {resposta.status_code}")
    return resposta


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta as súmulas da Turma de Uniformização (um único pedido)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente)
        captura = guardar(conexao, pasta_dados, FONTE_ID, URL_PDF, resposta, exec_id)
        conexao.commit()
        lidas = ler_pdf(textos_das_paginas(captura.conteudo))
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"pdf:rotulo-sumula-tu"},
            len(lidas),
            captura.id,
        )
        for sumula in lidas:
            if sumula.numero in vistos:
                contagens["itens_com_erro"] += 1
                continue
            vistos.add(sumula.numero)
            situacoes[sumula.situacao] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(sumula.numero), orgao=ORGAO)
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, ORGAO, str(sumula.numero), FONTE_ID
            )
            if sumula.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    sumula.texto,
                    "ENUNCIADO",
                    {
                        "bloco": sumula.bloco,
                        "url_pdf": URL_PDF,
                        "metodo_texto": METODO_TEXTO,
                        "versao_pypdf": versao_pypdf(),
                    },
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
            "não aparece no PDF de súmulas da Turma de Uniformização do TJSP",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
            orgao=ORGAO,
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["itens_lidos"] = len(vistos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_PDF,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê o PDF e mostra totais e três súmulas, sem gravar no banco."""
    sumulas = ler_pdf(textos_das_paginas(_obter(cliente).content))
    return {
        "url": URL_PDF,
        "sumulas": len(sumulas),
        "situacoes": dict(Counter(s.situacao for s in sumulas)),
        "exemplos": [{"numero": s.numero, "texto": s.texto} for s in sumulas[:3]],
    }
