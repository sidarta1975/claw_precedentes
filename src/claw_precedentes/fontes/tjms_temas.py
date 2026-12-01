"""Leitura comum dos temas de IRDR e IAC do TJMS (páginas ``/nugepnac/irdr`` e ``/nugepnac/iac``).

Cada tema é um cartão: cabeçalho "Tema: <n> - <assunto>", "Processo n.: <processo>
(Distribuído em: <data>)" e a questão submetida a julgamento; o cartão liga um PDF do tema.
Na aba "Distribuição", a tabela ``listaProcessos<IRDR|IAC>`` traz, por processo, magistrado,
assunto e situação.

Texto (``html_v1`` + pontas): a questão do cartão (``QUESTAO``), como está no HTML.
Situação: a coluna "Situação" da linha da tabela com o mesmo processo; sem linha, a frase fixa
de "sem marca".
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

TRIBUNAL = "TJMS"
MODULO = "coleta"
METODO_TEXTO = f"{METODO_HTML}+pontas"

_CARTAO = re.compile(r'(?is)<div class="card h-100[^"]*">(.*?)</a>')
_CABECALHO = re.compile(r'(?is)<div class="card-header[^"]*"[^>]*>(.*?)</div>')
_PARAGRAFO = re.compile(r"(?is)<p\b[^>]*>(.*?)</p>")
_TEMA = re.compile(r"^Tema:\s*(\d+)\s*-\s*(.*)$", re.S)
_PROCESSO = re.compile(r"Processo n\.:\s*(.+?)\s*\(Distribuído\s+em:\s*([\d/]+)\)")
_LINHA = re.compile(r"(?is)<tr\b[^>]*>(.*?)</tr>")
_CELULA = re.compile(r"(?is)<td\b[^>]*>(.*?)</td>")


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    url: str
    descricao: str

    @property
    def sem_marca(self) -> str:
        """Situação quando o processo não está na tabela de distribuição."""
        return f"Sem situação na tabela de distribuição de {self.especie} do TJMS"


@dataclass(frozen=True)
class Tema:
    """Tema lido do cartão."""

    posicao: int
    numero: int
    assunto: str
    processo: str
    distribuicao: str
    questao: str
    pdf: str | None


def _limpo(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(fragmento)).strip()


def ler_pagina(fonte: str) -> tuple[list[Tema], dict[str, list[str]]]:
    """Temas dos cartões e linhas da tabela de distribuição (processo → células)."""
    temas: list[Tema] = []
    for posicao, cartao in enumerate(_CARTAO.findall(fonte), start=1):
        cabecalho = _CABECALHO.search(cartao)
        tema = _TEMA.match(_limpo(cabecalho.group(1))) if cabecalho else None
        paragrafos = _PARAGRAFO.findall(cartao)
        processo = _PROCESSO.search(_limpo(paragrafos[0])) if paragrafos else None
        if tema is None or processo is None or len(paragrafos) < 2:
            raise FonteInvalida(f"cartão {posicao} fora do padrão")
        pdf = re.search(r'href="([^"]+\.pdf)', cartao)
        temas.append(
            Tema(
                posicao,
                int(tema.group(1)),
                tema.group(2).strip(),
                processo.group(1),
                processo.group(2),
                aparar_pontas(texto_html_v1(paragrafos[1])),
                pdf.group(1) if pdf else None,
            )
        )
    if not temas:
        raise FonteInvalida("página sem nenhum cartão 'Tema: <n>'")
    distribuicao: dict[str, list[str]] = {}
    tabela = re.search(r'(?is)<table id="listaProcessos[^"]*".*?</table>', fonte)
    for linha in _LINHA.findall(tabela.group(0)) if tabela else []:
        celulas = [_limpo(c) for c in _CELULA.findall(linha)]
        if len(celulas) == 5:
            distribuicao.setdefault(celulas[1], celulas)
    return temas, distribuicao


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTemas) -> None:
    enderecos = json.dumps({"pagina": config.url})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tjms_temas",
            config.fonte_id,
            TRIBUNAL,
            config.descricao,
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
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigTemas,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todos os temas da página (um único pedido)."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente, config.url)
        captura = guardar(conexao, pasta_dados, config.fonte_id, config.url, resposta, exec_id)
        conexao.commit()
        temas, distribuicao = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {"html:card-tema", "html:listaProcessos"},
            len(temas),
            captura.id,
        )
        for tema in temas:
            if tema.numero in vistos or not tema.questao:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE" if tema.numero in vistos else "QUEBRA_COLETA",
                    {
                        "motivo": f"tema {tema.numero} repetido ou sem questão",
                        "texto": tema.questao,
                    },
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=tema.posicao,
                    impressao_item="sha256:"
                    + hashlib.sha256(f"{tema.numero}\n{tema.questao}".encode()).hexdigest(),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(tema.numero)
            linha = distribuicao.get(tema.processo)
            situacao = linha[4] if linha else config.sem_marca
            situacoes[situacao] += 1
            contagens["temas_lidos"] += 1
            external_id = formar(TRIBUNAL, config.especie, str(tema.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, str(tema.numero), config.fonte_id
            )
            campos = {
                "assunto": tema.assunto,
                "processo": tema.processo,
                "distribuido_em": tema.distribuicao,
                "linha_distribuicao": linha,
                "pdf_tema": tema.pdf,
                "url_pagina": config.url,
                "metodo_texto": METODO_TEXTO,
            }
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                tema.questao,
                "QUESTAO",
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
            config.especie,
            vistos,
            f"não aparece na página de temas de {config.especie} do TJMS",
            (hoje or date.today()).isoformat(),
            f"fontes.{config.fonte_id}",
        )
        contagens["saltos_novos"] = len(saltos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(
            conexao, exec_id, MODULO, config.fonte_id, dict(contagens), _descrever_erro(erro)
        )
        raise
    execucao.concluir(conexao, exec_id, MODULO, config.fonte_id, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": config.url,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTemas) -> dict[str, Any]:
    """Lê a página e mostra totais e três temas, sem gravar no banco."""
    temas, distribuicao = ler_pagina(_obter(cliente, config.url).text)
    return {
        "url": config.url,
        "temas": len(temas),
        "numeros": [t.numero for t in temas],
        "sem_linha_na_tabela": [t.numero for t in temas if t.processo not in distribuicao],
        "exemplos": [{"numero": t.numero, "questao": t.questao[:200]} for t in temas[:3]],
    }
