"""Leitura comum dos IRDR e IAC admitidos do TJDFT (páginas do NUGEPNAC).

A lista completa em XLSX (``lista-completa-de-irdrs-*.xlsx``) não traz as teses nem a
numeração dos temas para os incidentes inadmitidos; as páginas "IRDR's Admitidos" e "IAC's
Admitidos" trazem questão e tese de cada tema numerado, por isso são a fonte do texto.

Regra própria do site (``tjdft_v1``, decisão 2 do dono de 2026-12-01, opção c), aplicada
igual a todos os itens:

- um item vai de um ``<h2>`` até o próximo; o título "IRDR <n> - <situação>" dá número e
  situação; sem número no título (página de IAC), valem as células "Tema:" e "Situação:" da
  tabela do item;
- parágrafos (``<p>``) lidos por ``html_v1``; para reconhecer rótulos, espaços repetidos e
  U+00A0 contam como um espaço;
- rótulos: "Questão Submetida a Julgamento:" e "Tese(s) Firmada(s):"; o conteúdo é o resto do
  parágrafo do rótulo mais os parágrafos seguintes, até um parágrafo que começa por "•",
  outro rótulo, "Observações do NUGEP:" ou a tabela; partes juntadas com ``\\n``;
- texto: a tese (``TESE``); sem ela, a questão (``QUESTAO``);
- "Observações do NUGEP" e as células da tabela (rótulo e valor) vão para os campos.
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

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TJDFT"
MODULO = "coleta"
METODO_TEXTO = f"{METODO_HTML}+tjdft_v1"

_H2 = re.compile(r"(?is)<h2\b[^>]*>(.*?)</h2>")
_PARAGRAFO = re.compile(r"(?is)<p\b[^>]*>(.*?)</p>")
_CELULA = re.compile(r"(?is)<td\b[^>]*>(.*?)</td>")
_TITULO = re.compile(r"^(IRDR|IAC)\s+(\d+)\s*-\s*(.+)$")
_ROTULOS = {"Questão Submetida a Julgamento:": "questao", "Tese(s) Firmada(s):": "tese"}
_FIM = ("•", "Observações do NUGEP:")
_NUMERO_TEMA = re.compile(r"^(IRDR|IAC)\s+(\d+)$")


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    url: str
    descricao: str


@dataclass
class Tema:
    """Tema lido da página."""

    posicao: int
    titulo: str
    numero: int | None = None
    situacao: str = ""
    campos: dict[str, list[str]] = field(default_factory=dict)
    observacoes: list[str] = field(default_factory=list)
    tabela: dict[str, str] = field(default_factory=dict)

    def campo(self, nome: str) -> str:
        """Conteúdo do campo, partes juntadas com ``\\n``."""
        return aparar_pontas("\n".join(self.campos.get(nome, [])))

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, tese) se houver; senão (``QUESTAO``, questão) ou vazio."""
        tese = self.campo("tese")
        if tese:
            return "TESE", tese
        questao = self.campo("questao")
        return ("QUESTAO", questao) if questao else ("", "")


def _chave(texto: str) -> str:
    return re.sub(r"[ \t\xa0]+", " ", texto).strip()


def _tabela(fragmento: str) -> dict[str, str]:
    dados: dict[str, str] = {}
    for celula in _CELULA.findall(fragmento):
        partes = [_chave(texto_html_v1(p)) for p in _PARAGRAFO.findall(celula)]
        partes = [p for p in partes if p]
        if partes and partes[0].endswith(":"):
            dados[partes[0]] = " ".join(partes[1:])
    return dados


def ler_pagina(fonte: str, config: ConfigTemas) -> list[Tema]:
    """Temas na ordem da página."""
    cabecalhos = list(_H2.finditer(fonte))
    temas: list[Tema] = []
    for indice, cabecalho in enumerate(cabecalhos):
        fim = cabecalhos[indice + 1].start() if indice + 1 < len(cabecalhos) else len(fonte)
        bloco = fonte[cabecalho.end() : fim]
        titulo = _chave(texto_html_v1(cabecalho.group(1)))
        if config.especie not in titulo:
            continue
        tema = Tema(len(temas) + 1, titulo)
        corpo, _, resto = bloco.partition("<table")
        tema.tabela = _tabela("<table" + resto) if resto else {}
        achado = _TITULO.match(titulo)
        if achado is not None and achado.group(1) == config.especie:
            tema.numero = int(achado.group(2))
            tema.situacao = _chave(achado.group(3))
        else:
            numero = _NUMERO_TEMA.match(tema.tabela.get("Tema:", ""))
            tema.numero = int(numero.group(2)) if numero else None
            tema.situacao = tema.tabela.get("Situação:", "")
        aberto: str | None = None
        for bruto in _PARAGRAFO.findall(corpo):
            texto = aparar_pontas(texto_html_v1(bruto))
            chave = _chave(texto)
            if not chave:
                continue
            rotulo = next((r for r in _ROTULOS if chave.startswith(r)), None)
            if rotulo is not None:
                aberto = _ROTULOS[rotulo]
                resto_texto = aparar_pontas(texto[_posicao_apos(texto, rotulo) :])
                tema.campos[aberto] = [resto_texto] if resto_texto else []
                continue
            if chave.startswith(_FIM):
                aberto = "observacoes" if chave.startswith("Observações do NUGEP:") else None
                if aberto is None and "Observações do NUGEP:" in chave:
                    aberto = "observacoes"
                continue
            if aberto == "observacoes":
                tema.observacoes.append(texto)
            elif aberto is not None:
                tema.campos[aberto].append(texto)
        temas.append(tema)
    if not temas:
        raise FonteInvalida(f"página sem nenhum título de {config.especie}")
    return temas


def _posicao_apos(texto: str, rotulo: str) -> int:
    """Posição logo depois do rótulo no texto original (espaços do rótulo podem variar)."""
    padrao = r"[ \t\xa0]*".join(re.escape(p) for p in rotulo.split(" "))
    achado = re.match(r"[ \t\xa0]*" + padrao, texto)
    return achado.end() if achado else len(rotulo)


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
            "fontes.tjdft_temas",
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


def _impressao(*partes: str) -> str:
    return "sha256:" + hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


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
    tipos: Counter[str] = Counter()
    vistos: set[int] = set()
    try:
        resposta = _obter(cliente, config.url)
        captura = guardar(conexao, pasta_dados, config.fonte_id, config.url, resposta, exec_id)
        conexao.commit()
        temas = ler_pagina(resposta.text, config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {f"rotulo:{r}" for t in temas for r in t.campos} | {"html:h2-tema"},
            len(temas),
            captura.id,
        )
        for tema in temas:
            if tema.numero is None or not tema.situacao:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": "tema sem número ou situação", "titulo": tema.titulo},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=tema.posicao,
                    impressao_item=_impressao(tema.titulo),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            if tema.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"tema repetido na página: {tema.numero}", "titulo": tema.titulo},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=tema.posicao,
                    impressao_item=_impressao(tema.titulo, tema.tipo_e_texto[1]),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(tema.numero)
            situacoes[tema.situacao] += 1
            contagens["temas_lidos"] += 1
            tipo, texto = tema.tipo_e_texto
            external_id = formar(TRIBUNAL, config.especie, str(tema.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, str(tema.numero), config.fonte_id
            )
            campos = {
                "titulo": tema.titulo,
                "questao": tema.campo("questao") or None,
                "tese": tema.campo("tese") or None,
                "observacoes": tema.observacoes,
                "tabela": tema.tabela,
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
                    situacao=tema.situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=tema.situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            config.especie,
            vistos,
            f"não aparece na página de {config.especie} admitidos do TJDFT",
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
    """Lê a página e mostra totais e três temas, sem gravar no banco."""
    temas = ler_pagina(_obter(cliente, config.url).text, config)
    return {
        "url": config.url,
        "temas": len(temas),
        "numeros": [t.numero for t in temas],
        "situacoes": dict(Counter(t.situacao for t in temas)),
        "tipos": dict(Counter(t.tipo_e_texto[0] or "sem texto" for t in temas)),
        "exemplos": [
            {"numero": t.numero, "tipo_e_texto": (t.tipo_e_texto[0], t.tipo_e_texto[1][:200])}
            for t in temas[:3]
        ],
    }
