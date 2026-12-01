"""Leitura comum de páginas com as súmulas numa tabela de duas colunas (número e teor).

Formato: uma ``<table>`` cuja primeira célula de cada linha é "Súmula <n>", às vezes com
marca de situação entre parênteses ("Súmula 66 (Revogada)"), e a segunda é o teor. A linha de
cabeçalho ("Súmula" / "Teor") é ignorada. Usada pela TJSC e por outros tribunais com a mesma
estrutura.

Texto (``html_v1`` + pontas): a segunda célula inteira. A marca entre parênteses sai do
número e vira a situação; sem marca, vale a frase fixa de "sem marca" da fonte. Linhas sem
texto na primeira célula (separadores) são ignoradas.

Duas opções por fonte, desligadas por padrão:
- ``rotulo_primeira_linha``: o número vem da primeira linha da primeira célula; as demais
  linhas (julgamento, publicação) vão para ``dados_rotulo``;
- ``corte_linha_em_branco``: o texto vai até a primeira linha em branco da segunda célula; o
  resto (referência do incidente de origem) vai para ``depois_do_texto``.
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

ESPECIE = "SUMULA"
MODULO = "coleta"
TEXTO_TIPO = "ENUNCIADO"
METODO_TEXTO = f"{METODO_HTML}+pontas"

_TABELA = re.compile(r"(?is)<table\b.*?</table>")
_LINHA = re.compile(r"(?is)<tr\b[^>]*>(.*?)</tr>")
_CELULA = re.compile(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>")
_NUMERO = re.compile(r"^Súmula\s+(?:n[º°.]\s*)?(\d+)\s*(?:\(([^()]+)\))?$", re.I)


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTabela:
    """Fonte de súmulas em tabela."""

    fonte_id: str
    tribunal: str
    url: str
    descricao: str
    sem_marca: str
    rotulo_primeira_linha: bool = False
    corte_linha_em_branco: bool = False


@dataclass(frozen=True)
class Linha:
    """Súmula lida: número, marca literal, teor e link da primeira célula."""

    posicao: int
    numero: int
    rotulo: str
    marca: str | None
    texto: str
    link: str | None
    dados_rotulo: str = ""
    depois_do_texto: str = ""


def _rotulo(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(fragmento)).strip()


def ler_pagina(
    fonte: str, config: ConfigTabela | None = None
) -> tuple[list[Linha], list[tuple[int, str, str]]]:
    """Súmulas da tabela e linhas rejeitadas (posição, motivo, conteúdo)."""
    primeira_linha = config is not None and config.rotulo_primeira_linha
    corte = config is not None and config.corte_linha_em_branco
    tabelas = [t for t in _TABELA.findall(fonte) if _NUMERO.match(_primeira(t, primeira_linha))]
    if len(tabelas) != 1:
        raise FonteInvalida(f"esperada 1 tabela de súmulas, achadas {len(tabelas)}")
    linhas: list[Linha] = []
    rejeitadas: list[tuple[int, str, str]] = []
    for posicao, bruta in enumerate(_LINHA.findall(tabelas[0]), start=1):
        celulas = _CELULA.findall(bruta)
        if not celulas:
            continue
        rotulo, dados_rotulo = _rotulo_e_dados(celulas[0], primeira_linha)
        if not rotulo or rotulo.lower() in ("súmula", "súmulas", "número"):
            continue
        achado = _NUMERO.match(rotulo)
        texto = aparar_pontas(texto_html_v1(celulas[1])) if len(celulas) == 2 else ""
        depois = ""
        if corte and texto:
            partes = re.split(r"\n[ \t\xa0]*\n", texto, maxsplit=1)
            texto = aparar_pontas(partes[0])
            depois = aparar_pontas(partes[1]) if len(partes) > 1 else ""
        if achado is None or len(celulas) != 2 or not texto:
            conteudo = "\n".join(_rotulo(c) for c in celulas)
            rejeitadas.append((posicao, f"linha fora do padrão: {rotulo!r}", conteudo))
            continue
        link = re.search(r'href="([^"]+)"', celulas[0])
        linhas.append(
            Linha(
                posicao,
                int(achado.group(1)),
                rotulo,
                achado.group(2).strip() if achado.group(2) else None,
                texto,
                link.group(1) if link else None,
                dados_rotulo,
                depois,
            )
        )
    if not linhas:
        raise FonteInvalida("tabela sem nenhuma súmula")
    return linhas, rejeitadas


def _rotulo_e_dados(fragmento: str, primeira_linha: bool) -> tuple[str, str]:
    if not primeira_linha:
        return _rotulo(fragmento), ""
    linhas = [aparar_pontas(x) for x in texto_html_v1(fragmento).split("\n")]
    linhas = [x for x in linhas if x]
    if not linhas:
        return "", ""
    return re.sub(r"\s+", " ", linhas[0]), "\n".join(linhas[1:])


def _primeira(tabela: str, primeira_linha: bool = False) -> str:
    for bruta in _LINHA.findall(tabela):
        celulas = _CELULA.findall(bruta)
        if celulas:
            rotulo, _ = _rotulo_e_dados(celulas[0], primeira_linha)
            if _NUMERO.match(rotulo):
                return rotulo
    return ""


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTabela) -> None:
    enderecos = json.dumps({"pagina": config.url})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tabela_sumulas",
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
    config: ConfigTabela,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todas as súmulas da tabela (um único pedido)."""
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
        linhas, rejeitadas = ler_pagina(resposta.text, config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {"tabela:sumula-teor"},
            len(linhas) + len(rejeitadas),
            captura.id,
        )
        for posicao, motivo, conteudo in rejeitadas:
            contagens["itens_com_erro"] += 1
            if registro.registrar_rejeicao(
                conexao,
                "QUEBRA_COLETA",
                {"motivo": motivo, "conteudo": conteudo},
                exec_id,
                fonte_id=config.fonte_id,
                posicao=posicao,
                impressao_item=_impressao(conteudo),
                captura_id=captura.id,
            ):
                contagens["eventos_erro_novos"] += 1
        for linha in linhas:
            if linha.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"súmula repetida na tabela: {linha.numero}", "texto": linha.texto},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=linha.posicao,
                    impressao_item=_impressao(linha.rotulo, linha.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(linha.numero)
            situacao = linha.marca or config.sem_marca
            situacoes[situacao] += 1
            external_id = formar(config.tribunal, ESPECIE, str(linha.numero))
            enunciado = registro.Enunciado(
                external_id, config.tribunal, ESPECIE, None, str(linha.numero), config.fonte_id
            )
            campos = {
                "rotulo": linha.rotulo,
                "marca_situacao": linha.marca,
                "link": linha.link,
                "dados_rotulo": linha.dados_rotulo or None,
                "depois_do_texto": linha.depois_do_texto or None,
                "posicao_na_tabela": linha.posicao,
                "url_pagina": config.url,
                "metodo_texto": METODO_TEXTO,
            }
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                linha.texto,
                TEXTO_TIPO,
                campos,
                captura.id,
                exec_id,
                situacao=situacao,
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
            f"não aparece na tabela de súmulas ({config.fonte_id})",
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


def inspecionar(cliente: ClienteHttp, config: ConfigTabela) -> dict[str, Any]:
    """Lê a tabela e mostra totais e três súmulas, sem gravar no banco."""
    linhas, rejeitadas = ler_pagina(_obter(cliente, config.url).text, config)
    numeros = {linha.numero for linha in linhas}
    maior = max(numeros)
    return {
        "url": config.url,
        "sumulas": len(linhas),
        "maior_numero": maior,
        "ausentes": [n for n in range(1, maior + 1) if n not in numeros],
        "rejeitadas": [(p, m) for p, m, _ in rejeitadas],
        "situacoes": dict(Counter(linha.marca or config.sem_marca for linha in linhas)),
        "exemplos": [{"numero": x.numero, "texto": x.texto[:300]} for x in linhas[:3]],
    }
