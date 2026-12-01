"""Leitura comum dos temas de IRDR e IAC do TJAM (artigos do NUGEP, ``?showall=1``).

O artigo é paginado ("Página 1 de 13"); com ``showall=1`` o Joomla entrega todas as páginas
juntas. Cada tema é uma ``<table>``: a primeira linha traz "Tema" e o número (e o processo);
as demais trazem pares de rótulo (``th``) e valor (``td``): relator, órgão, datas, "Questão(ões)
submetida(s) a julgamento", "Tese(s) firmada(s)", suspensões e "Situação do Tema".

Texto (``html_v1`` + pontas): a tese (``TESE``); vazia, a questão (``QUESTAO``, com o rótulo
no plural ou no singular).
Situação: o valor literal de "Situação do Tema". Valor que é só um traço ("-") significa
"ainda não há" e conta como vazio.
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

TRIBUNAL = "TJAM"
MODULO = "coleta"
METODO_TEXTO = f"{METODO_HTML}+pontas"
ROTULO_QUESTAO = "Questão(ões) submetida(s) a julgamento"
ROTULO_QUESTAO_2 = "Questão submetida a julgamento"
ROTULO_TESE = "Tese(s) firmada(s)"
ROTULO_SITUACAO = "Situação do Tema"

_TABELA = re.compile(r"(?is)<table\b.*?</table>")
_LINHA = re.compile(r"(?is)<tr\b[^>]*>(.*?)</tr>")
_CELULA = re.compile(r"(?is)<(t[dh])\b[^>]*>(.*?)</\1>")
_TEMA = re.compile(r"^Tema\s*(\d+)\b")


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    url: str
    descricao: str


@dataclass(frozen=True)
class Tema:
    """Tema lido: número, processo e campos (rótulo → valor)."""

    posicao: int
    numero: int
    cabecalho: str
    campos: dict[str, str]

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, tese) se houver; senão (``QUESTAO``, questão) ou vazio."""
        tese = self.campos.get(ROTULO_TESE, "")
        if tese:
            return "TESE", tese
        questao = self.campos.get(ROTULO_QUESTAO, "") or self.campos.get(ROTULO_QUESTAO_2, "")
        return ("QUESTAO", questao) if questao else ("", "")


def _chave(fragmento: str) -> str:
    return re.sub(r"[\s\xa0]+", " ", texto_html_v1(fragmento)).strip()


def ler_pagina(fonte: str) -> list[Tema]:
    """Temas na ordem da página."""
    temas: list[Tema] = []
    for tabela in _TABELA.findall(fonte):
        linhas = _LINHA.findall(tabela)
        if not linhas:
            continue
        primeira = _CELULA.findall(linhas[0])
        cabecalho = " ".join(_chave(c) for _, c in primeira)
        numero = _TEMA.match(cabecalho)
        if numero is None:
            continue
        campos: dict[str, str] = {}
        for linha in linhas[1:]:
            celulas = _CELULA.findall(linha)
            for indice, (tag, conteudo) in enumerate(celulas):
                if tag.lower() == "th" and indice + 1 < len(celulas):
                    rotulo = _chave(conteudo)
                    valor = aparar_pontas(texto_html_v1(celulas[indice + 1][1]))
                    if valor in ("-", "–"):
                        valor = ""  # o site usa traço para "ainda não há"
                    campos.setdefault(rotulo, valor)
        temas.append(Tema(len(temas) + 1, int(numero.group(1)), cabecalho, campos))
    if not temas:
        raise FonteInvalida("página sem nenhuma tabela de tema")
    return temas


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
            "fontes.tjam_temas",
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
    """Coleta todos os temas do artigo (um único pedido)."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente, config.url)
        captura = guardar(conexao, pasta_dados, config.fonte_id, config.url, resposta, exec_id)
        conexao.commit()
        temas = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {"tabela:tema"} | {f"rotulo:{r}" for r in (ROTULO_QUESTAO, ROTULO_SITUACAO)},
            len(temas),
            captura.id,
        )
        for tema in temas:
            tipo, texto = tema.tipo_e_texto
            situacao = tema.campos.get(ROTULO_SITUACAO, "")
            if tema.numero in vistos or not situacao:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE" if tema.numero in vistos else "QUEBRA_COLETA",
                    {
                        "motivo": f"tema {tema.numero} repetido ou sem situação",
                        "campos": tema.campos,
                    },
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=tema.posicao,
                    impressao_item="sha256:"
                    + hashlib.sha256(json.dumps(tema.campos, sort_keys=True).encode()).hexdigest(),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(tema.numero)
            situacoes[situacao[:40]] += 1
            contagens["temas_lidos"] += 1
            external_id = formar(TRIBUNAL, config.especie, str(tema.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, str(tema.numero), config.fonte_id
            )
            campos = {
                "cabecalho": tema.cabecalho,
                "campos": tema.campos,
                "url_pagina": config.url,
                "metodo_texto": METODO_TEXTO,
            }
            if texto:
                tipos[tipo] += 1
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
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            config.especie,
            vistos,
            f"não aparece no artigo de {config.especie} do NUGEP do TJAM",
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
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTemas) -> dict[str, Any]:
    """Lê o artigo e mostra totais e três temas, sem gravar no banco."""
    temas = ler_pagina(_obter(cliente, config.url).text)
    return {
        "url": config.url,
        "temas": len(temas),
        "numeros": [t.numero for t in temas],
        "tipos": dict(Counter(t.tipo_e_texto[0] or "sem texto" for t in temas)),
        "rotulos": dict(Counter(r for t in temas for r in t.campos)),
        "exemplos": [{"numero": t.numero, "texto": t.tipo_e_texto[1][:200]} for t in temas[:3]],
    }
