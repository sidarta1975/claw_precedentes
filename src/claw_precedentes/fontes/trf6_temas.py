"""Leitura comum dos IRDR e IAC do TRF6 pela página do NUGEPNAC (``/institucional/nugepnac/``).

A página tem uma tabela por espécie. A primeira linha é o cabeçalho ("Número do IRDR" ou
"Número do IAC", a questão, "Último andamento", "Tese firmada"), e cada linha seguinte é um
incidente.

Primeira coluna: o processo (``1003201-08.2022.4.06.0000``) ou, quando o TRF6 publica
numeração própria, ``<ESPÉCIE>/TRF6 n.<n>`` seguido de ``Proc. <processo>``. O processo pode vir
partido por quebra de linha ou espaço depois do traço.

Identificador (decisão do dono de 2026-12-01, opção a):
- sem numeração oficial, o ``NUMERO`` é o número do processo só com dígitos
  (``TRF6:IRDR:10032010820224060000``), sem saltos de numeração;
- com numeração oficial, o ``NUMERO`` é o número oficial (como em todos os tribunais), o
  processo vai para os campos e os saltos são registrados; se o mesmo processo já estava no
  banco pelo número do processo, grava-se um evento ``LIGACAO`` entre os dois identificadores.
- numa mesma tabela, ou todas as linhas têm número oficial, ou nenhuma tem.

Texto (``html_v1`` + pontas): "Tese firmada" (``TESE``); vazia, a questão (``QUESTAO``).
Situação: o "Último andamento" literal.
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

TRIBUNAL = "TRF6"
MODULO = "coleta"
URL_PAGINA = "https://portal.trf6.jus.br/institucional/nugepnac/"
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
COLUNA_ANDAMENTO = "Último andamento"
COLUNA_TESE = "Tese firmada"

_TABELA = re.compile(r"(?is)<table\b.*?</table>")
_LINHA = re.compile(r"(?is)<tr\b[^>]*>(.*?)</tr>")
_CELULA = re.compile(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>")
_PROCESSO = re.compile(r"^(?:\d{7}-\s*\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}|\d{20})$")
_OFICIAL = re.compile(r"^(IRDR|IAC)/TRF6 n\.\s*(\d+)\s+Proc\.\s*(.+)$", re.S)


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class ConfigTemas:
    """O que muda entre IRDR e IAC."""

    fonte_id: str
    especie: str
    descricao: str

    @property
    def primeira_coluna(self) -> str:
        """Cabeçalho que identifica a tabela da espécie."""
        return f"Número do {self.especie}"


@dataclass(frozen=True)
class Incidente:
    """Linha da tabela: processo literal, colunas (rótulo, valor) e posição."""

    posicao: int
    processo: str
    colunas: tuple[tuple[str, str], ...]
    numero_oficial: int | None = None

    @property
    def numero_processo(self) -> str:
        """Número do processo só com dígitos."""
        return re.sub(r"\D", "", self.processo)

    @property
    def numero(self) -> str:
        """Número oficial, se houver; senão o número do processo só com dígitos."""
        return str(self.numero_oficial) if self.numero_oficial is not None else self.numero_processo

    def valor(self, rotulo: str) -> str:
        """Valor da coluna, ou vazio."""
        return next((v for r, v in self.colunas if r == rotulo), "")

    @property
    def situacao(self) -> str:
        """Último andamento literal."""
        return self.valor(COLUNA_ANDAMENTO)

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, tese) se houver; senão (``QUESTAO``, a questão)."""
        tese = self.valor(COLUNA_TESE)
        return ("TESE", tese) if tese else ("QUESTAO", self.colunas[1][1])


def _texto(fragmento: str) -> str:
    return aparar_pontas(texto_html_v1(fragmento))


def _rotulo(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(fragmento)).strip()


def ler_pagina(
    html: str, config: ConfigTemas
) -> tuple[list[Incidente], list[tuple[int, str, str]], list[str]]:
    """Incidentes da tabela, linhas rejeitadas (posição, motivo, conteúdo) e cabeçalho."""
    achadas: list[list[list[str]]] = []
    for tabela in _TABELA.findall(html):
        linhas = [_CELULA.findall(linha) for linha in _LINHA.findall(tabela)]
        if linhas and linhas[0] and _rotulo(linhas[0][0]) == config.primeira_coluna:
            achadas.append(linhas)
    if len(achadas) != 1:
        raise FonteInvalida(f"esperada 1 tabela '{config.primeira_coluna}', achadas {len(achadas)}")
    cabecalho = [_rotulo(c) for c in achadas[0][0]]
    if len(cabecalho) != 4 or cabecalho[2:] != [COLUNA_ANDAMENTO, COLUNA_TESE]:
        raise FonteInvalida(f"cabeçalho fora do padrão: {cabecalho}")
    linhas = achadas[0][1:]
    com_numero = any(_OFICIAL.match(_texto(c[0])) for c in linhas if c)
    incidentes: list[Incidente] = []
    rejeitadas: list[tuple[int, str, str]] = []
    for posicao, celulas in enumerate(linhas, start=1):
        valores = [_texto(c) for c in celulas]
        conteudo = "\n".join(valores)
        if len(valores) != len(cabecalho):
            rejeitadas.append((posicao, f"linha com {len(valores)} células", conteudo))
            continue
        oficial = _OFICIAL.match(valores[0])
        if com_numero and (oficial is None or oficial.group(1) != config.especie):
            rejeitadas.append((posicao, f"linha sem número oficial: {valores[0]!r}", conteudo))
            continue
        processo = oficial.group(3).strip() if oficial is not None else valores[0]
        if not _PROCESSO.match(processo) or not valores[1]:
            rejeitadas.append(
                (posicao, f"processo ou questão fora do padrão: {valores[0]!r}", conteudo)
            )
            continue
        incidentes.append(
            Incidente(
                posicao,
                processo,
                tuple(zip(cabecalho, valores, strict=True)),
                int(oficial.group(2)) if oficial is not None else None,
            )
        )
    return incidentes, rejeitadas, cabecalho


def _obter(cliente: ClienteHttp) -> httpx.Response:
    resposta = cliente.obter(URL_PAGINA)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PAGINA}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigTemas) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.trf6_temas",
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


def _ligar(
    conexao: sqlite3.Connection,
    config: ConfigTemas,
    item: Incidente,
    external_id: str,
    exec_id: str,
    captura_id: int,
) -> bool:
    """Grava ``LIGACAO`` se o processo já estava no banco pelo número do processo."""
    anterior = formar(TRIBUNAL, config.especie, item.numero_processo)
    if (
        conexao.execute("SELECT 1 FROM enunciado WHERE external_id = ?", (anterior,)).fetchone()
        is None
    ):
        return False
    ja = conexao.execute(
        "SELECT 1 FROM evento WHERE tipo_evento = 'LIGACAO' AND external_id = ?"
        " AND json_extract(dados_json, '$.identificador_anterior') = ?",
        (external_id, anterior),
    ).fetchone()
    if ja is not None:
        return False
    registro.gravar_evento(
        conexao,
        "LIGACAO",
        {
            "identificador_anterior": anterior,
            "identificador_novo": external_id,
            "processo": item.processo,
            "motivo": "numeração oficial publicada pelo TRF6 (decisão do dono, 2026-12-01)",
        },
        exec_id,
        external_id=external_id,
        fonte_id=config.fonte_id,
        captura_id=captura_id,
    )
    return True


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigTemas,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta todos os incidentes da tabela da espécie (um único pedido)."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: set[str] = set()
    try:
        resposta = _obter(cliente)
        captura = guardar(conexao, pasta_dados, config.fonte_id, URL_PAGINA, resposta, exec_id)
        conexao.commit()
        incidentes, rejeitadas, cabecalho = ler_pagina(resposta.text, config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {f"coluna:{c}" for c in cabecalho},
            len(incidentes) + len(rejeitadas),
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
        for item in incidentes:
            if item.numero in vistos:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"processo repetido na tabela: {item.processo}"},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=item.posicao,
                    impressao_item=_impressao(*(v for _, v in item.colunas)),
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
            campos = {
                "processo": item.processo,
                "colunas": [{"rotulo": r, "valor": v} for r, v in item.colunas],
                "posicao_na_tabela": item.posicao,
                "url_pagina": URL_PAGINA,
                "metodo_texto": METODO_TEXTO,
                "corte_pontas": CORTE_PONTAS,
                "numero_oficial": item.numero_oficial,
                "identificador": (
                    "número oficial do TRF6"
                    if item.numero_oficial is not None
                    else "número do processo só com dígitos (decisão do dono, 2026-12-01)"
                ),
            }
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
                situacao=item.situacao,
            )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
            if item.numero_oficial is not None and _ligar(
                conexao, config, item, external_id, exec_id, captura.id
            ):
                contagens["ligacoes_novas"] += 1
        oficiais = {i.numero_oficial for i in incidentes if i.numero_oficial is not None}
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            config.especie,
            oficiais,
            f"não aparece na tabela de {config.especie} do NUGEPNAC do TRF6",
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
        "url": URL_PAGINA,
        "maior_numero": max(oficiais) if oficiais else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigTemas) -> dict[str, Any]:
    """Lê a tabela e mostra totais e três incidentes, sem gravar no banco."""
    incidentes, rejeitadas, cabecalho = ler_pagina(_obter(cliente).text, config)
    return {
        "url": URL_PAGINA,
        "cabecalho": cabecalho,
        "incidentes": len(incidentes),
        "rejeitadas": [(p, m) for p, m, _ in rejeitadas],
        "situacoes": dict(Counter(i.situacao for i in incidentes)),
        "exemplos": [
            {
                "numero": i.numero,
                "processo": i.processo,
                "situacao": i.situacao,
                "tipo_e_texto": i.tipo_e_texto,
            }
            for i in incidentes[:3]
        ],
    }
