"""Leitura comum dos IRDR e IAC do TRF5 pelos PDFs de levantamento do NUGEPNAC.

O TRF5 só publica os incidentes em dois PDFs ("Levantamento do quantitativo de IRDRs" e "de
IACs"), ligados na página ``/index.php/nugepnac/irdr-e-iac``. O nome do arquivo muda a cada
atualização, então o endereço do PDF é lido da página a cada coleta.

Regra própria do site (``trf5_v1``, decisão 2 do dono de 2026-12-01, opção c), aplicada igual
a todos os itens, sobre o texto de cada página pelo ``pypdf`` (``pdf_pypdf_v1``):

- a primeira página é a capa e não é lida; a primeira linha das demais é o cabeçalho
  "LEVANTAMENTO DO QUANTITATIVO DE …" e sai; as páginas são juntadas com ``\\n``;
- linhas "IRDR <ano>" e "IAC <ano>" são títulos de grupo e não pertencem a item;
- um item começa na linha que é só o número do processo (IRDR) ou "IAC Nº <n>" (IAC);
- rótulos, no começo da linha: "Situação <valor>", "Processo Paradigma <valor>",
  "Questão submetida a" + "julgamento", "Tese" ou "Tese firmada", "Anotações" ou
  "Anotações NUGEPNAC", "Observações" + "NUGEPNAC", e datas ("Data …", "Admissão …",
  "Julgamento …", até a linha que termina em data ou fica sem valor);
- o conteúdo de "Questão", "Tese" e "Anotações" são as linhas seguintes até outro rótulo,
  linha em branco ou novo item, juntadas com ``\\n`` como o ``pypdf`` as entrega;
- linha fora de rótulo e de conteúdo torna o item rejeitado (``QUEBRA_COLETA``).

Texto: "Tese" (``TESE``); sem ela, "Questão submetida a julgamento" (``QUESTAO``); sem as
duas (item só com anotações), sem texto.
Situação: o valor literal de "Situação".

Identificador: IAC pelo número oficial ("IAC Nº <n>"). O TRF5 não numera os IRDR: o
``NUMERO`` é o número do processo só com dígitos, como decidido pelo dono para o TRF6
(2026-12-01, opção a), sem saltos.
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
from urllib.parse import urljoin

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import aparar_pontas
from claw_precedentes.extracao_pdf import textos_das_paginas, versao_pypdf
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TRF5"
MODULO = "coleta"
URL_PAGINA = "https://www.trf5.jus.br/index.php/nugepnac/irdr-e-iac"
METODO_TEXTO = "pdf_pypdf_v1+trf5_v1"

_CABECALHO = re.compile(r"^\s*LEVANTAMENTO DO QUANTITATIVO DE (IRDRs|IACs)\b.*$")
_GRUPO = re.compile(r"^\s*(IRDR|IAC) \d{4}\s*$")
_PROCESSO = re.compile(r"^\s*(\d{7}[-.]\d{2}\.\d{4}\.4\.05\.\d{3,4})\s*$")
_IAC = re.compile(r"^\s*IAC Nº\s*(\d+)\s*$")
_SITUACAO = re.compile(r"^\s*Situação\s+(.*?)\s*$")
_PARADIGMA = re.compile(r"^\s*Processo Paradigma\s+(.*?)\s*$")
_DATA = re.compile(r"^\s*(Data\b|Admissão\b|Julgamento\b)")
_DATA_FIM = re.compile(r"(\d{2}/\d{2}/\d{4})\s*$")
_ROTULOS_SOZINHOS = {
    "Tese": "tese",
    "Tese firmada": "tese",
    "Anotações": "anotacoes",
    "Anotações NUGEPNAC": "anotacoes",
}
_ROTULOS_EM_DUAS = {
    ("Questão submetida a", "julgamento"): "questao",
    ("Observações", "NUGEPNAC"): "anotacoes",
}


class FonteInvalida(RuntimeError):
    """A página ou o PDF não têm a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    marca_pdf: str
    descricao: str


@dataclass
class Item:
    """Incidente lido do PDF."""

    posicao: int
    inicio: str
    numero_oficial: int | None
    processo: str | None
    situacao: str = ""
    paradigma: str = ""
    campos: dict[str, list[str]] = field(default_factory=dict)
    datas: list[str] = field(default_factory=list)
    linhas: list[str] = field(default_factory=list)
    erro: str | None = None

    @property
    def numero(self) -> str:
        """Número oficial (IAC) ou número do processo só com dígitos (IRDR)."""
        if self.numero_oficial is not None:
            return str(self.numero_oficial)
        return re.sub(r"\D", "", self.processo or "")

    def campo(self, nome: str) -> str:
        """Conteúdo do campo, com as linhas como o ``pypdf`` as entrega, sem as pontas."""
        return aparar_pontas("\n".join(self.campos.get(nome, [])))

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, tese) se houver; senão (``QUESTAO``, questão) ou vazio."""
        tese = self.campo("tese")
        if tese:
            return "TESE", tese
        questao = self.campo("questao")
        return ("QUESTAO", questao) if questao else ("", "")


def _linhas(paginas: list[str]) -> list[str]:
    linhas: list[str] = []
    for indice, pagina in enumerate(paginas):
        if indice == 0:
            continue
        partes = pagina.split("\n")
        if not partes or not _CABECALHO.match(partes[0]):
            raise FonteInvalida(f"página {indice + 1} sem o cabeçalho do levantamento")
        linhas.extend(partes[1:])
    return linhas


def ler_pdf(paginas: list[str], config: ConfigTemas) -> list[Item]:
    """Itens do PDF, na ordem; itens com ``erro`` preenchido são rejeitados."""
    linhas = _linhas(paginas)
    itens: list[Item] = []
    atual: Item | None = None
    aberto: str | None = None
    i = 0
    while i < len(linhas):
        linha = linhas[i]
        limpa = linha.strip()
        processo = _PROCESSO.match(linha) if config.especie == "IRDR" else None
        iac = _IAC.match(linha) if config.especie == "IAC" else None
        if processo or iac:
            atual = Item(
                len(itens) + 1,
                limpa,
                int(iac.group(1)) if iac else None,
                processo.group(1) if processo else None,
            )
            itens.append(atual)
            aberto = None
            i += 1
            continue
        if _GRUPO.match(linha):
            aberto = None
            i += 1
            continue
        if atual is None:
            if limpa:
                raise FonteInvalida(f"texto antes do primeiro item: {limpa!r}")
            i += 1
            continue
        atual.linhas.append(linha)
        if not limpa:
            aberto = None
            i += 1
            continue
        seguinte = linhas[i + 1].strip() if i + 1 < len(linhas) else ""
        dupla = _ROTULOS_EM_DUAS.get((limpa, seguinte))
        if dupla is not None:
            atual.linhas.append(linhas[i + 1])
            aberto = dupla
            atual.campos.setdefault(dupla, [])
            i += 2
            continue
        if limpa in _ROTULOS_SOZINHOS:
            aberto = _ROTULOS_SOZINHOS[limpa]
            atual.campos.setdefault(aberto, [])
            i += 1
            continue
        situacao = _SITUACAO.match(linha)
        paradigma = _PARADIGMA.match(linha)
        if situacao is not None:
            atual.situacao = situacao.group(1)
            aberto = None
        elif paradigma is not None:
            atual.paradigma = paradigma.group(1)
            aberto = None
        elif _DATA.match(linha):
            data = limpa
            while not _DATA_FIM.search(data) and i + 1 < len(linhas):
                proxima = linhas[i + 1].strip()
                if not proxima or _DATA.match(proxima) or proxima in _ROTULOS_SOZINHOS:
                    break
                if (proxima, linhas[i + 2].strip() if i + 2 < len(linhas) else "") in (
                    _ROTULOS_EM_DUAS
                ):
                    break
                i += 1
                atual.linhas.append(linhas[i])
                data = f"{data} {proxima}"
            atual.datas.append(data)
            aberto = None
        elif aberto is not None:
            atual.campos[aberto].append(linha)
        elif atual.erro is None:
            atual.erro = f"linha fora de rótulo: {limpa!r}"
        i += 1
    if not itens:
        raise FonteInvalida(f"PDF sem nenhum item de {config.especie}")
    for item in itens:
        if item.erro is None and not item.situacao:
            item.erro = "item sem 'Situação'"
    return itens


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def endereco_pdf(html: str, config: ConfigTemas) -> str:
    """Endereço do PDF da espécie, lido da página (um único link esperado)."""
    links = sorted(
        {
            urljoin(URL_PAGINA, h)
            for h in re.findall(r'href="([^"]+\.PDF)"', html, re.I)
            if config.marca_pdf in h
        }
    )
    if len(links) != 1:
        raise FonteInvalida(f"esperado 1 PDF com '{config.marca_pdf}', achados {len(links)}")
    endereco: str = links[0]
    return endereco


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTemas, url_pdf: str) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA, "pdf": url_pdf})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.trf5_temas",
            config.fonte_id,
            TRIBUNAL,
            config.descricao,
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


def _campos(item: Item, url_pdf: str, atualizacao: str | None) -> dict[str, Any]:
    return {
        "inicio": item.inicio,
        "processo": item.processo,
        "numero_oficial": item.numero_oficial,
        "processo_paradigma": item.paradigma or None,
        "questao": item.campo("questao") or None,
        "tese": item.campo("tese") or None,
        "anotacoes": item.campo("anotacoes") or None,
        "datas": item.datas,
        "bloco": item.linhas,
        "atualizacao_documento": atualizacao,
        "url_pdf": url_pdf,
        "url_pagina": URL_PAGINA,
        "metodo_texto": METODO_TEXTO,
        "versao_pypdf": versao_pypdf(),
        "identificador": (
            "número oficial do TRF5"
            if item.numero_oficial is not None
            else "número do processo só com dígitos (regra do dono para o TRF6, 2026-12-01)"
        ),
    }


def _atualizacao(paginas: list[str]) -> str | None:
    achado = re.search(r"Atualizado em (\d{2}/\d{2}/\d{4})", paginas[0]) if paginas else None
    return achado.group(1) if achado else None


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigTemas,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todos os itens do PDF da espécie (dois pedidos: página e PDF)."""
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: set[str] = set()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    try:
        pagina = _obter(cliente, URL_PAGINA)
        guardar(conexao, pasta_dados, config.fonte_id, URL_PAGINA, pagina, exec_id)
        url_pdf = endereco_pdf(pagina.text, config)
        _registrar_fonte(conexao, config, url_pdf)
        conexao.commit()
        resposta = _obter(cliente, url_pdf)
        captura = guardar(conexao, pasta_dados, config.fonte_id, url_pdf, resposta, exec_id)
        conexao.commit()
        paginas = textos_das_paginas(captura.conteudo)
        atualizacao = _atualizacao(paginas)
        itens = ler_pdf(paginas, config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {"pdf:trf5_v1"} | {f"campo:{c}" for i in itens if i.erro is None for c in i.campos},
            len(itens),
            captura.id,
        )
        for item in itens:
            if item.erro is not None:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": item.erro, "conteudo": "\n".join([item.inicio, *item.linhas])},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=item.posicao,
                    impressao_item=_impressao(item.inicio, *item.linhas),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            if item.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {
                        "motivo": f"{config.especie} repetido no PDF: {item.inicio}",
                        "situacao": item.situacao,
                        "texto": item.tipo_e_texto[1],
                    },
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=item.posicao,
                    impressao_item=_impressao(item.inicio, *item.linhas),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(item.numero)
            situacoes[item.situacao] += 1
            contagens["itens_lidos"] += 1
            tipo, texto = item.tipo_e_texto
            external_id = formar(TRIBUNAL, config.especie, item.numero)
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, config.especie, None, item.numero, config.fonte_id
            )
            if texto:
                tipos[tipo] += 1
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    texto,
                    tipo,
                    _campos(item, url_pdf, atualizacao),
                    captura.id,
                    exec_id,
                    situacao=item.situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=item.situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        oficiais = {i.numero_oficial for i in itens if i.numero_oficial is not None}
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            config.especie,
            oficiais,
            f"não aparece no PDF de levantamento de {config.especie} do TRF5",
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
        "url": url_pdf,
        "maior_numero": max(oficiais) if oficiais else None,
        "atualizacao_documento": atualizacao,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTemas) -> dict[str, Any]:
    """Lê a página e o PDF e mostra totais e três itens, sem gravar no banco."""
    url_pdf = endereco_pdf(_obter(cliente, URL_PAGINA).text, config)
    paginas = textos_das_paginas(_obter(cliente, url_pdf).content)
    itens = ler_pdf(paginas, config)
    return {
        "url": url_pdf,
        "atualizacao_documento": _atualizacao(paginas),
        "itens": len(itens),
        "rejeitados": [(i.posicao, i.inicio, i.erro) for i in itens if i.erro],
        "repetidos": [n for n, q in Counter(i.numero for i in itens).items() if q > 1],
        "situacoes": dict(Counter(i.situacao for i in itens)),
        "tipos": dict(Counter(i.tipo_e_texto[0] for i in itens)),
        "exemplos": [
            {"numero": i.numero, "situacao": i.situacao, "tipo_e_texto": i.tipo_e_texto}
            for i in itens[:3]
        ],
    }
