"""Leitura comum de páginas de súmulas em blocos "título + parágrafos" (TRF2, TRU2 e TJDFT).

As duas páginas têm o mesmo formato: o corpo da página (``field--name-body`` ou
``field-content text-formatted``) traz, para cada súmula, um bloco de título ("Súmula nº <n>",
às vezes com marca de situação: "Súmula 46 - CANCELADA") seguido dos parágrafos do verbete.

Regra de texto (``html_v1`` + pontas), igual em todos os itens:
- parágrafos do verbete juntados com ``\\n``;
- parágrafo que começa por rótulo em negrito ("<strong>OBSERVAÇÃO:</strong>",
  "<strong>CANCELADA:</strong>") ou em itálico ("<em>Observação</em>:") é nota: vai para
  ``campos_fonte_json.notas``;
- marca de situação: no título ("- CANCELADA", "– Cancelada", "(cancelada)", "(alterada -
  vd. súmula 20)", literal) ou no começo do verbete
  ("(CANCELADA)") sai do texto e vira a situação; verbete que é só a notícia do cancelamento
  ("Cancelada na sessão …") fica sem texto, e a notícia vai para as notas;
- as referências de processo e de publicação que o tribunal põe no mesmo parágrafo do
  verbete ficam no texto, como publicadas (não há regra única que as separe).

Situação literal: a marca de situação, se houver; senão, a primeira nota ("OBSERVAÇÃO: …");
senão, a frase fixa de "sem marca".
"""

from __future__ import annotations

import hashlib
import html as html_lib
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

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

ESPECIE = "SUMULA"
MODULO = "coleta"
TEXTO_TIPO = "ENUNCIADO"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"

_BLOCO = re.compile(r"(?is)<(h[1-6]|p)\b[^>]*>(.*?)</\1>")
_TITULO = re.compile(
    r"^Súmula\s+(?:n[º°o.]\s*)?(\d+)\s*"
    r"(?:[-–]\s*(CANCELADA|Cancelada|REVOGADA|Revogada)|\(([^()]+)\))?$"
)
_TITULO_BRUTO = re.compile(r"Súmula\s+(?:n[º°o.]\s*)?\d+")
_NOTA = re.compile(
    r"(?is)^\s*(?:<strong>\s*([^<]{1,40}?:)\s*</strong>|<em>\s*([^<]{1,40}?)\s*</em>\s*:)"
)
_MARCA_INICIO = re.compile(r"^\((CANCELADA|REVOGADA)\)\s*")
_SO_CANCELAMENTO = re.compile(r"^(Cancelada|Revogada)\b")


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigPagina:
    """O que muda entre as páginas."""

    fonte_id: str
    tribunal: str
    url: str
    descricao: str
    sem_marca: str


@dataclass
class SumulaLida:
    """Súmula lida da página."""

    posicao: int
    numero: int
    titulo: str
    marca: str | None = None
    paragrafos: list[str] = field(default_factory=list)
    notas: list[str] = field(default_factory=list)

    @property
    def texto(self) -> str:
        """Verbete sem a marca de situação; vazio se só houver notícia de cancelamento."""
        return aparar_pontas("\n".join(self.paragrafos))

    def situacao(self, sem_marca: str) -> str:
        """Marca, primeira nota ou a frase de sem marca."""
        if self.marca:
            return self.marca
        return self.notas[0] if self.notas else sem_marca


def _limpo(fragmento: str) -> str:
    return re.sub(r"[\s​]+", " ", html_lib.unescape(re.sub(r"<[^>]+>", "", fragmento)))


def _corpo(fonte: str) -> str:
    primeiro = _TITULO_BRUTO.search(fonte)
    if primeiro is None:
        raise FonteInvalida("página sem título 'Súmula <n>'")
    inicio = max(
        fonte.rfind(marcador, 0, primeiro.start())
        for marcador in (
            "field--name-body",
            "field-content text-formatted",
            "parent-fieldname-text",
        )
    )
    if inicio < 0:
        raise FonteInvalida("corpo da página não encontrado")
    fim = fonte.find("</div>", primeiro.start())
    return fonte[inicio : fim if fim > 0 else len(fonte)]


def ler_pagina(fonte: str) -> list[SumulaLida]:
    """Súmulas na ordem da página."""
    sumulas: list[SumulaLida] = []
    atual: SumulaLida | None = None
    for _tag, bruto in _BLOCO.findall(_corpo(fonte)):
        limpo = _limpo(bruto).strip()
        titulo = _TITULO.match(limpo)
        if titulo is not None:
            marca = titulo.group(2).upper() if titulo.group(2) else titulo.group(3)
            atual = SumulaLida(len(sumulas) + 1, int(titulo.group(1)), limpo, marca)
            sumulas.append(atual)
            continue
        if atual is None or not limpo:
            continue
        nota = _NOTA.match(bruto)
        if nota is not None:
            atual.notas.append(aparar_pontas(texto_html_v1(bruto)))
            continue
        texto = aparar_pontas(texto_html_v1(bruto))
        if not atual.paragrafos:
            inicio = _MARCA_INICIO.match(texto)
            so_cancelamento = _SO_CANCELAMENTO.match(texto)
            if inicio is not None:
                atual.marca = atual.marca or inicio.group(1)
                texto = texto[inicio.end() :]
            elif so_cancelamento is not None:
                atual.marca = atual.marca or so_cancelamento.group(1).upper()
                atual.notas.append(texto)
                continue
        atual.paragrafos.append(texto)
    if not sumulas:
        raise FonteInvalida("página sem nenhuma súmula")
    return sumulas


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigPagina) -> None:
    enderecos = json.dumps({"pagina": config.url})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.trf2_paginas_sumulas",
            config.fonte_id,
            config.tribunal,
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


def _impressao(*partes: str) -> str:
    return "sha256:" + hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigPagina,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todas as súmulas da página (um único pedido)."""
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
        sumulas = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao, config.fonte_id, exec_id, {"html:titulo-sumula"}, len(sumulas), captura.id
        )
        for sumula in sumulas:
            if sumula.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {
                        "motivo": f"súmula repetida na página: {sumula.numero}",
                        "texto": sumula.texto,
                    },
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=sumula.posicao,
                    impressao_item=_impressao(sumula.titulo, sumula.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(sumula.numero)
            situacao = sumula.situacao(config.sem_marca)
            situacoes[situacao] += 1
            external_id = formar(config.tribunal, ESPECIE, str(sumula.numero))
            enunciado = registro.Enunciado(
                external_id, config.tribunal, ESPECIE, None, str(sumula.numero), config.fonte_id
            )
            campos = {
                "titulo": sumula.titulo,
                "marca_situacao": sumula.marca,
                "notas": sumula.notas,
                "posicao_na_pagina": sumula.posicao,
                "url_pagina": config.url,
                "metodo_texto": METODO_TEXTO,
                "corte_pontas": CORTE_PONTAS,
            }
            if sumula.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    sumula.texto,
                    TEXTO_TIPO,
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
            contagens["sumulas_lidas"] += 1
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            config.tribunal,
            ESPECIE,
            vistos,
            f"não aparece na página de súmulas ({config.fonte_id})",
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


def inspecionar(cliente: ClienteHttp, config: ConfigPagina) -> dict[str, Any]:
    """Lê a página e mostra totais e três súmulas, sem gravar no banco."""
    sumulas = ler_pagina(_obter(cliente, config.url).text)
    numeros = {s.numero for s in sumulas}
    maior = max(numeros)
    return {
        "url": config.url,
        "sumulas": len(sumulas),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "situacoes": dict(Counter(s.situacao(config.sem_marca) for s in sumulas)),
        "exemplos": [{"numero": s.numero, "texto": s.texto[:300]} for s in sumulas[:3]],
    }
