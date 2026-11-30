"""Fonte: dados abertos do STJ, conjunto ``precedentes-qualificados`` (Temas.csv).

O texto do enunciado é ``teseFirmada`` quando preenchida, senão
``questaoSubmetidaAJulgamento``, exatamente como está no CSV decodificado.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import re
import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx

from claw_precedentes import execucao
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.identificador import IdentificadorInvalido, formar
from claw_precedentes.registro import Enunciado, gravar_evento, registrar_versao

log = logging.getLogger(__name__)

FONTE_ID = "stj-precedentes-qualificados"
TRIBUNAL = "STJ"
MODULO = "coleta"
URL_CONJUNTO = "https://dadosabertos.web.stj.jus.br/dataset/precedentes-qualificados"
NOME_TEMAS = "temas.csv"
ROTULO_ATUALIZACAO = "Dados atualizados pela última vez"
CODIFICACOES = ("utf-8-sig", "cp1252")
SEPARADORES = (",", ";")
CAMPOS_OBRIGATORIOS = frozenset({"sequencialPrecedente", "tipoPrecedente", "numeroPrecedente"})
CAMPO_TESE = "teseFirmada"
CAMPO_QUESTAO = "questaoSubmetidaAJulgamento"
PONTO_A_CADA = 200

# tipoPrecedente (sem acento, minúsculo) → espécie. Valor fora daqui: QUEBRA_COLETA.
ESPECIES = {
    "tema": "TEMA_REPETITIVO",
    "tema repetitivo": "TEMA_REPETITIVO",
    "repetitivo": "TEMA_REPETITIVO",
    "recurso repetitivo": "TEMA_REPETITIVO",
    "rr": "TEMA_REPETITIVO",
    "iac": "IAC",
    "incidente de assuncao de competencia": "IAC",
    "sirdr": "SIRDR",
    "controversia": "CONTROVERSIA",
    "puil": "PUIL",
}


# Formato de data das páginas do portal ("30 de novembro de 2026"), não vocabulário jurídico.
MESES = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}
_DATA_POR_EXTENSO = re.compile(r"(\d{1,2}) de (\S+) de (\d{4})")


class FonteInvalida(RuntimeError):
    """A página ou o arquivo do STJ não tem o formato esperado."""


@dataclass(frozen=True)
class Linha:
    numero_linha: int  # linha física do arquivo onde o registro começa
    campos: dict[str, str] | None
    erro: str | None
    valores: tuple[str, ...] = ()

    def impressao(self) -> str:
        """SHA-256 do JSON da linha (campos com nomes; sem cabeçalho, os valores lidos)."""
        conteudo: object = self.campos if self.campos is not None else list(self.valores)
        serial = json.dumps(conteudo, ensure_ascii=False, sort_keys=True)
        return "sha256:" + hashlib.sha256(serial.encode("utf-8")).hexdigest()


def _chave(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


def especie_de(tipo_precedente: str) -> str | None:
    return ESPECIES.get(_chave(tipo_precedente))


@dataclass(frozen=True)
class Recurso:
    """Recurso do conjunto, como aparece nas páginas HTML do portal."""

    id: str
    nome: str
    url_download: str | None
    url_pagina: str | None
    atualizado_em: str | None = None
    atualizado_data: date | None = None

    def para_relatorio(self) -> dict[str, Any]:
        """Campos do recurso em forma serializável."""
        dados = asdict(self)
        dados["atualizado_data"] = (
            self.atualizado_data.isoformat() if self.atualizado_data else None
        )
        return dados


@dataclass
class _ItemEmLeitura:
    id: str
    profundidade: int = 1
    nome: str = ""
    url_download: str | None = None
    url_pagina: str | None = None


class _LeitorConjunto(HTMLParser):
    """Lê os ``li.resource-item`` da página do conjunto."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.itens: list[_ItemEmLeitura] = []
        self._atual: _ItemEmLeitura | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        atributos = {k: v or "" for k, v in attrs}
        classes = atributos.get("class", "").split()
        if tag == "li":
            if self._atual is not None:
                self._atual.profundidade += 1
            elif "resource-item" in classes and atributos.get("data-id"):
                self._atual = _ItemEmLeitura(atributos["data-id"].strip())
            return
        if tag != "a" or self._atual is None:
            return
        href = atributos.get("href", "").strip()
        if "heading" in classes:
            self._atual.nome = atributos.get("title", "").strip()
            self._atual.url_pagina = href or None
        elif f"/resource/{self._atual.id}/download/" in href:
            self._atual.url_download = href

    def handle_endtag(self, tag: str) -> None:
        if tag != "li" or self._atual is None:
            return
        self._atual.profundidade -= 1
        if self._atual.profundidade == 0:
            self.itens.append(self._atual)
            self._atual = None


class _LeitorTabela(HTMLParser):
    """Lê os pares ``<th>``/``<td>`` da tabela de metadados da página de recurso."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pares: list[tuple[str, str]] = []
        self._celula: str | None = None
        self._texto: list[str] = []
        self._rotulo: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("th", "td"):
            self._celula = tag
            self._texto = []

    def handle_data(self, data: str) -> None:
        if self._celula is not None:
            self._texto.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != self._celula:
            return
        texto = " ".join("".join(self._texto).split())
        if tag == "th":
            self._rotulo = texto
        elif self._rotulo is not None:
            self.pares.append((self._rotulo, texto))
            self._rotulo = None
        self._celula = None


def recursos_da_pagina(html: str, url_base: str) -> list[Recurso]:
    """Recursos listados na página do conjunto, com endereços absolutos."""
    leitor = _LeitorConjunto()
    leitor.feed(html)
    leitor.close()
    return [
        Recurso(
            id=item.id,
            nome=item.nome,
            url_download=urljoin(url_base, item.url_download) if item.url_download else None,
            url_pagina=urljoin(url_base, item.url_pagina) if item.url_pagina else None,
        )
        for item in leitor.itens
    ]


def converter_data(texto: str) -> date | None:
    """Converte '30 de novembro de 2026' em data; formato desconhecido devolve None."""
    achado = _DATA_POR_EXTENSO.fullmatch(" ".join(texto.lower().split()))
    if achado is None:
        return None
    mes = MESES.get(_chave(achado.group(2)))
    if mes is None:
        return None
    try:
        return date(int(achado.group(3)), mes, int(achado.group(1)))
    except ValueError:
        return None


def data_da_pagina_recurso(html: str) -> tuple[str | None, date | None]:
    """Valor literal e convertido de 'Dados atualizados pela última vez'."""
    leitor = _LeitorTabela()
    leitor.feed(html)
    leitor.close()
    for rotulo, valor in leitor.pares:
        if _chave(rotulo) == _chave(ROTULO_ATUALIZACAO):
            return valor, converter_data(valor)
    return None, None


def recursos_temas(recursos: list[Recurso]) -> list[Recurso]:
    """Só os recursos chamados ``Temas.csv``, na ordem da página."""
    temas = [r for r in recursos if _chave(r.nome) == NOME_TEMAS]
    if not temas:
        raise FonteInvalida("nenhum recurso Temas.csv na página do conjunto")
    return temas


def escolher(recursos: list[Recurso], recurso_id: str | None) -> Recurso:
    """Escolhe o Temas.csv: o pedido, o único ou o de data mais recente, sem desempatar."""
    if recurso_id is not None:
        pedidos = [r for r in recursos if r.id == recurso_id]
        if not pedidos:
            raise FonteInvalida(f"recurso {recurso_id} não encontrado")
        if pedidos[0].url_download is None:
            raise FonteInvalida(f"recurso {recurso_id} sem endereço de download")
        return pedidos[0]
    candidatos = [r for r in recursos if r.url_download is not None]
    if not candidatos:
        raise FonteInvalida("nenhum Temas.csv com endereço de download")
    if len(candidatos) == 1:
        return candidatos[0]
    ids = ", ".join(r.id for r in candidatos)
    sem_data = [r.id for r in candidatos if r.atualizado_data is None]
    if sem_data:
        raise FonteInvalida(
            f"data de atualização ausente em {', '.join(sem_data)};"
            f" escolha com --recurso entre {ids}"
        )
    ordenados = sorted(candidatos, key=lambda r: r.atualizado_data or date.min, reverse=True)
    if ordenados[0].atualizado_data == ordenados[1].atualizado_data:
        raise FonteInvalida(
            f"Temas.csv com a mesma data de atualização; escolha com --recurso entre {ids}"
        )
    return ordenados[0]


GuardarResposta = Callable[[str, httpx.Response], None]


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _levantar_temas(cliente: ClienteHttp, guardar_resposta: GuardarResposta) -> list[Recurso]:
    """Página do conjunto e página de cada Temas.csv; devolve os Temas.csv com data."""
    resposta = _obter(cliente, URL_CONJUNTO)
    guardar_resposta(URL_CONJUNTO, resposta)
    temas = recursos_temas(recursos_da_pagina(resposta.text, URL_CONJUNTO))
    completos: list[Recurso] = []
    for recurso in temas:
        if recurso.url_pagina is None:
            completos.append(recurso)
            continue
        pagina = _obter(cliente, recurso.url_pagina)
        guardar_resposta(recurso.url_pagina, pagina)
        literal, data = data_da_pagina_recurso(pagina.text)
        completos.append(replace(recurso, atualizado_em=literal, atualizado_data=data))
    return completos


def decodificar(conteudo: bytes) -> tuple[str, str]:
    """Decodifica sem alterar os bytes guardados; devolve texto e codificação usada."""
    for codificacao in CODIFICACOES:
        try:
            return conteudo.decode(codificacao), codificacao
        except UnicodeDecodeError:
            continue
    raise FonteInvalida("codificação não reconhecida")


@dataclass(frozen=True)
class Rejeicao:
    """Linha não gravada: tipo do evento, motivo e dados extras do evento."""

    tipo_evento: str
    motivo: str
    dados: dict[str, Any] = field(default_factory=dict)


def detectar_separador(texto: str) -> str:
    """Primeiro separador cujo cabeçalho tem os campos obrigatórios; senão FonteInvalida."""
    for separador in SEPARADORES:
        try:
            cabecalho = next(csv.reader(io.StringIO(texto, newline=""), delimiter=separador))
        except (StopIteration, csv.Error):
            continue
        if CAMPOS_OBRIGATORIOS <= set(cabecalho):
            return separador
    raise FonteInvalida(
        f"nenhum separador entre {list(SEPARADORES)} dá cabeçalho com {sorted(CAMPOS_OBRIGATORIOS)}"
    )


def ler_linhas(texto: str, separador: str) -> tuple[list[str], Iterator[Linha]]:
    """Cabeçalho e linhas do CSV; linha quebrada vem com ``erro``."""
    leitor = csv.reader(io.StringIO(texto, newline=""), delimiter=separador)
    try:
        cabecalho = next(leitor)
    except (StopIteration, csv.Error) as erro:
        raise FonteInvalida("CSV sem cabeçalho legível") from erro

    def linhas() -> Iterator[Linha]:
        while True:
            inicio = leitor.line_num + 1  # linha física onde o registro começa
            try:
                valores = next(leitor)
            except StopIteration:
                return
            except csv.Error as erro:
                yield Linha(inicio, None, f"csv: {erro}")
                continue
            if not valores:
                continue
            if len(valores) != len(cabecalho):
                yield Linha(
                    inicio,
                    None,
                    f"{len(valores)} campos, esperado {len(cabecalho)}",
                    tuple(valores),
                )
                continue
            yield Linha(inicio, dict(zip(cabecalho, valores, strict=True)), None, tuple(valores))

    return cabecalho, linhas()


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"conjunto": URL_CONJUNTO})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.stj_precedentes_qualificados",
            FONTE_ID,
            TRIBUNAL,
            "STJ dados abertos — precedentes qualificados (Temas.csv)",
            "CSV",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _rejeicao_ja_registrada(
    conexao: sqlite3.Connection, tipo_evento: str, numero_linha: int, impressao: str
) -> bool:
    """Já existe evento do mesmo tipo, fonte, número de linha e conteúdo da linha."""
    achado = conexao.execute(
        "SELECT 1 FROM evento WHERE tipo_evento = ? AND fonte_id = ?"
        " AND json_extract(dados_json, '$.linha') = ?"
        " AND json_extract(dados_json, '$.sha256_linha') = ? LIMIT 1",
        (tipo_evento, FONTE_ID, numero_linha, impressao),
    ).fetchone()
    return achado is not None


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    recurso_id: str | None = None,
) -> dict[str, Any]:
    """Coleta completa. Devolve contagens e listas para o relatório."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    erros: list[dict[str, Any]] = []

    def guardar_resposta(url: str, resposta: httpx.Response) -> None:
        guardar(conexao, pasta_dados, FONTE_ID, url, resposta, exec_id)

    try:
        temas = _levantar_temas(cliente, guardar_resposta)
        recurso = escolher(temas, recurso_id)
        url_csv = str(recurso.url_download)
        resposta_csv = _obter(cliente, url_csv)
        captura = guardar(conexao, pasta_dados, FONTE_ID, url_csv, resposta_csv, exec_id)
        texto, codificacao = decodificar(captura.conteudo)
        separador = detectar_separador(texto)
        log.info(
            "recurso %s (%s), codificação %s, separador %r",
            recurso.id,
            url_csv,
            codificacao,
            separador,
        )
        _, linhas = ler_linhas(texto, separador)
        vistos: dict[str, int] = {}
        for linha in linhas:
            contagens["linhas_lidas"] += 1
            rejeicao = _processar(
                conexao,
                pasta_dados,
                linha,
                captura.id,
                exec_id,
                {"_codificacao": codificacao, "_separador": separador},
                vistos,
                contagens,
                tipos,
                situacoes,
            )
            if rejeicao is not None:
                contagens["linhas_com_erro"] += 1
                erros.append({"linha": linha.numero_linha, "motivo": rejeicao.motivo})
                impressao = linha.impressao()
                if not _rejeicao_ja_registrada(
                    conexao, rejeicao.tipo_evento, linha.numero_linha, impressao
                ):
                    contagens["eventos_erro_novos"] += 1
                    gravar_evento(
                        conexao,
                        rejeicao.tipo_evento,
                        {
                            "linha": linha.numero_linha,
                            "sha256_linha": impressao,
                            "motivo": rejeicao.motivo,
                            "url": url_csv,
                            **rejeicao.dados,
                        },
                        exec_id,
                        fonte_id=FONTE_ID,
                        captura_id=captura.id,
                    )
            if contagens["linhas_lidas"] % PONTO_A_CADA == 0:
                conexao.commit()
                execucao.ponto(
                    conexao,
                    exec_id,
                    MODULO,
                    FONTE_ID,
                    dict(contagens),
                    f"linha {linha.numero_linha}",
                )
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "recurso": recurso.para_relatorio(),
        "outros_recursos": [r.id for r in temas if r.id != recurso.id],
        "temas_disponiveis": [r.para_relatorio() for r in temas],
        "codificacao": codificacao,
        "separador": separador,
        "contagens": dict(contagens),
        "tipoPrecedente": dict(tipos),
        "situacao": dict(situacoes),
        "erros": erros,
    }


def _processar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    linha: Linha,
    captura_id: int,
    exec_id: str,
    leitura: dict[str, str],
    vistos: dict[str, int],
    contagens: Counter[str],
    tipos: Counter[str],
    situacoes: Counter[str],
) -> Rejeicao | None:
    if linha.campos is None:
        return Rejeicao("QUEBRA_COLETA", linha.erro or "linha ilegível")
    campos = linha.campos
    tipo = campos.get("tipoPrecedente", "")
    tipos[tipo] += 1
    situacao = campos.get("situacao")
    situacoes[situacao or ""] += 1
    especie = especie_de(tipo)
    if especie is None:
        return Rejeicao("QUEBRA_COLETA", f"tipoPrecedente desconhecido: {tipo!r}")
    try:
        external_id = formar(TRIBUNAL, especie, campos.get("numeroPrecedente", ""))
    except IdentificadorInvalido as erro:
        return Rejeicao("QUEBRA_COLETA", f"identificador: {erro}")
    if external_id in vistos:
        return Rejeicao(
            "DUPLICIDADE",
            f"identificador repetido no arquivo: {external_id}",
            {"linha_mantida": vistos[external_id], "campos": dict(campos)},
        )
    vistos[external_id] = linha.numero_linha
    if campos.get(CAMPO_TESE, "").strip():
        campo_texto, texto_tipo = CAMPO_TESE, "TESE"
    elif campos.get(CAMPO_QUESTAO, "").strip():
        campo_texto, texto_tipo = CAMPO_QUESTAO, "QUESTAO"
    else:
        return Rejeicao("QUEBRA_COLETA", "sem teseFirmada nem questaoSubmetidaAJulgamento")
    demais = {k: v for k, v in campos.items() if k != campo_texto}
    demais.update(leitura)
    numero = external_id.rsplit(":", 1)[1]
    resultado = registrar_versao(
        conexao,
        pasta_dados,
        Enunciado(external_id, TRIBUNAL, especie, None, numero, FONTE_ID),
        campos[campo_texto],
        texto_tipo,
        demais,
        captura_id,
        exec_id,
        situacao=situacao,
    )
    contagens["enunciados_novos"] += int(resultado.novo_enunciado)
    contagens["versoes_novas"] += int(resultado.nova_versao)
    contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
    return None


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Compara os recursos Temas.csv do conjunto, sem gravar nada no banco."""
    temas = _levantar_temas(cliente, lambda _url, _resposta: None)
    relatorio: list[dict[str, Any]] = []
    for recurso in temas:
        item = recurso.para_relatorio()
        if recurso.url_download is None:
            item["erro"] = "sem endereço de download"
            relatorio.append(item)
            continue
        resposta = _obter(cliente, recurso.url_download)
        texto, codificacao = decodificar(resposta.content)
        try:
            separador = detectar_separador(texto)
        except FonteInvalida as erro:
            item.update({"bytes": len(resposta.content), "codificacao": codificacao})
            item["erro"] = str(erro)
            relatorio.append(item)
            continue
        cabecalho, linhas = ler_linhas(texto, separador)
        tipos: Counter[str] = Counter()
        situacoes: Counter[str] = Counter()
        total = quebradas = 0
        for linha in linhas:
            total += 1
            if linha.campos is None:
                quebradas += 1
                continue
            tipos[linha.campos.get("tipoPrecedente", "")] += 1
            situacoes[linha.campos.get("situacao", "")] += 1
        item.update(
            {
                "bytes": len(resposta.content),
                "sha256": hashlib.sha256(resposta.content).hexdigest(),
                "codificacao": codificacao,
                "separador": separador,
                "cabecalho": cabecalho,
                "linhas": total,
                "linhas_quebradas": quebradas,
                "tipoPrecedente": dict(tipos),
                "situacao": dict(situacoes),
            }
        )
        relatorio.append(item)
    try:
        escolhido: str | None = escolher(temas, None).id
        motivo = None
    except FonteInvalida as erro:
        escolhido, motivo = None, str(erro)
    return {"recursos": relatorio, "escolhido": escolhido, "motivo_sem_escolha": motivo}
