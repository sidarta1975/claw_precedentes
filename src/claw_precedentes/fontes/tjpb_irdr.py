"""Fonte: IRDR do TJPB pela página do NUGEPNAC (``/nugep/irdr``).

Cada tema é um ``<h3>Tema <n></h3>`` seguido de uma tabela de rótulo e valor: "Número do
Processo", "Matéria Discutida", "Situação", "Decisões" e "Teses".

Texto (``html_v1`` + pontas): "Teses" (``TESE``); vazia, "Matéria Discutida" (``QUESTAO``).
Situação: o valor literal de "Situação".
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
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TJPB"
ESPECIE = "IRDR"
MODULO = "coleta"
FONTE_ID = "tjpb-irdr"
URL_PAGINA = "https://www.tjpb.jus.br/nugep/irdr"
METODO_TEXTO = f"{METODO_HTML}+pontas"
DESCRICAO = "TJPB — IRDR pela página do NUGEPNAC"
ROTULOS = ("Número do Processo", "Matéria Discutida", "Situação", "Decisões", "Teses")

_TEMA = re.compile(r"(?is)<h3>\s*Tema\s+(\d+)\s*</h3>\s*(<table\b.*?</table>)")
_LINHA = re.compile(r"(?is)<tr\b[^>]*>(.*?)</tr>")
_CELULA = re.compile(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>")


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class Tema:
    """Tema lido: número e campos (rótulo → valor)."""

    posicao: int
    numero: int
    campos: dict[str, str]

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, teses) se houver; senão (``QUESTAO``, matéria discutida)."""
        tese = self.campos.get("Teses", "")
        return ("TESE", tese) if tese else ("QUESTAO", self.campos.get("Matéria Discutida", ""))


def ler_pagina(fonte: str) -> list[Tema]:
    """Temas na ordem da página."""
    temas: list[Tema] = []
    for posicao, (numero, tabela) in enumerate(_TEMA.findall(fonte), start=1):
        campos: dict[str, str] = {}
        for linha in _LINHA.findall(tabela):
            celulas = _CELULA.findall(linha)
            if len(celulas) != 2:
                raise FonteInvalida(f"tema {numero}: linha com {len(celulas)} células")
            rotulo = re.sub(r"\s+", " ", texto_html_v1(celulas[0])).strip()
            campos[rotulo] = aparar_pontas(texto_html_v1(celulas[1]))
        if tuple(campos) != ROTULOS:
            raise FonteInvalida(f"tema {numero}: rótulos fora do padrão {list(campos)}")
        temas.append(Tema(posicao, int(numero), campos))
    if not temas:
        raise FonteInvalida("página sem nenhum 'Tema <n>' com tabela")
    return temas


def _obter(cliente: ClienteHttp) -> httpx.Response:
    resposta = cliente.obter(URL_PAGINA)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PAGINA}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tjpb_irdr",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "HTML",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas da página (um único pedido)."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente)
        captura = guardar(conexao, pasta_dados, FONTE_ID, URL_PAGINA, resposta, exec_id)
        conexao.commit()
        temas = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao, FONTE_ID, exec_id, {f"rotulo:{r}" for r in ROTULOS}, len(temas), captura.id
        )
        for tema in temas:
            tipo, texto = tema.tipo_e_texto
            if tema.numero in vistos or not texto:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE" if tema.numero in vistos else "QUEBRA_COLETA",
                    {"motivo": f"tema {tema.numero} repetido ou sem texto", "campos": tema.campos},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=tema.posicao,
                    impressao_item="sha256:"
                    + hashlib.sha256(json.dumps(tema.campos, sort_keys=True).encode()).hexdigest(),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(tema.numero)
            situacao = tema.campos["Situação"]
            situacoes[situacao[:40]] += 1
            tipos[tipo] += 1
            contagens["temas_lidos"] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(tema.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(tema.numero), FONTE_ID
            )
            campos = {
                "campos": tema.campos,
                "posicao_na_pagina": tema.posicao,
                "url_pagina": URL_PAGINA,
                "metodo_texto": METODO_TEXTO,
            }
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                texto,
                tipo,
                campos,
                captura.id,
                exec_id,
                situacao=situacao,
            )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            vistos,
            "não aparece na página de IRDR do TJPB",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_PAGINA,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a página e mostra totais e três temas, sem gravar no banco."""
    temas = ler_pagina(_obter(cliente).text)
    return {
        "url": URL_PAGINA,
        "temas": len(temas),
        "numeros": [t.numero for t in temas],
        "tipos": dict(Counter(t.tipo_e_texto[0] for t in temas)),
        "exemplos": [{"numero": t.numero, "texto": t.tipo_e_texto[1][:200]} for t in temas[:3]],
    }
