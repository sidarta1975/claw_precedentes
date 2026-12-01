"""Fonte: Pangea do TRT4 (``pangea.trt4.jus.br``), consulta pública de precedentes qualificados.

Autorizado pelo dono em 2026-12-01: sem sessão nem login, com ``robots.txt``, origem
registrada como Pangea, nível ``CERTIFICADO_COM_RESSALVAS``. Usado para tribunais cujos
tipos estão em sistemas com sessão ou JavaScript, ou cuja página oficial está bloqueada.

A pesquisa é ``POST /api/documentos/pesquisa`` com ``{"filtro": {...}}`` de um órgão e
uma espécie, com ``resultadoCompleto`` (todos os documentos numa resposta) e ``cancelados``
(inclui os cancelados). Cada documento traz ``numero``, ``situacao``, ``questao``,
``tese`` (HTML), ``titulo`` e metadados.

Texto (``html_v1`` + pontas sobre o campo ``tese``):

- IRDR e IAC: ``tese`` (``TESE``); vazia, ``questao`` (``QUESTAO``);
- súmula e tese jurídica prevalecente: ``tese`` (``ENUNCIADO``); vazia, sem texto.

Quando a página do próprio tribunal é a fonte do tipo (``FONTES_OFICIAIS``), ela prevalece:
o Pangea não grava versão; se o texto oficial (sem diferença de espaços) não estiver contido
no texto do Pangea, grava-se ``DIVERGENCIA``.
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
from claw_precedentes.identificador import formar, normalizar_numero

log = logging.getLogger(__name__)

MODULO = "coleta"
URL_PESQUISA = "https://pangea.trt4.jus.br/api/documentos/pesquisa"
ORIGEM = "Pangea (pangea.trt4.jus.br)"
METODO_TEXTO = f"{METODO_HTML}+pontas (campo tese do Pangea)"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
SITUACAO_VAZIA = "Sem situação no Pangea"

ESPECIES: dict[str, str] = {"SUM": "SUMULA", "TJP": "TESE", "IRDR": "IRDR", "IAC": "IAC"}
ESPECIES_TEMA = frozenset({"IRDR", "IAC"})
FONTES_OFICIAIS: dict[tuple[str, str], str] = {
    ("TRT4", "SUM"): "trt4-sumulas",
    ("TRT4", "TJP"): "trt4-teses",
    ("TRT15", "SUM"): "trt15-sumulas",
}


class FonteInvalida(RuntimeError):
    """A resposta do Pangea não tem a estrutura esperada; a coleta para sem adivinhar."""


def tribunal_de(orgao: str) -> str:
    """``court_name`` do órgão do Pangea (``TRT2`` → ``TRT02``; demais iguais)."""
    achado = re.fullmatch(r"TRT(\d{1,2})", orgao)
    return f"TRT{int(achado.group(1)):02d}" if achado else orgao


@dataclass(frozen=True)
class ConfigPangea:
    """Órgão e espécie do Pangea a coletar."""

    orgao: str
    especie_pangea: str

    @property
    def especie(self) -> str:
        """Espécie do claw_precedentes."""
        return ESPECIES[self.especie_pangea]

    @property
    def tribunal(self) -> str:
        """``court_name`` do tribunal."""
        return tribunal_de(self.orgao)

    @property
    def fonte_id(self) -> str:
        """Identificador da fonte."""
        return f"pangea-{self.orgao.lower()}-{self.especie_pangea.lower()}"

    @property
    def fonte_oficial(self) -> str | None:
        """Fonte oficial do mesmo tipo, que prevalece sobre o Pangea."""
        return FONTES_OFICIAIS.get((self.orgao, self.especie_pangea))

    def filtro(self) -> dict[str, Any]:
        """Corpo da pesquisa (todos os documentos, inclusive cancelados)."""
        return {
            "filtro": {
                "buscaGeral": "",
                "cancelados": True,
                "suspensao": False,
                "ordenacaoTipo": "Nume",
                "ordenacaoModo": "Asc",
                "orgaos": [self.orgao],
                "especies": [self.especie_pangea],
                "locais": [],
                "resultadoCompleto": True,
                "pagina": 0,
            }
        }


@dataclass(frozen=True)
class Documento:
    """Documento do Pangea já lido."""

    numero: str
    situacao: str
    tipo_texto: str
    texto: str
    bruto: dict[str, Any]


def _texto(fragmento: object) -> str:
    return aparar_pontas(texto_html_v1(str(fragmento or "")))


def ler_resposta(dados: object, config: ConfigPangea) -> list[Documento]:
    """Documentos da resposta; levanta ``FonteInvalida`` se faltar a lista ou o total bater mal."""
    if not isinstance(dados, dict) or not isinstance(dados.get("resultados"), list):
        raise FonteInvalida("resposta sem 'resultados'")
    resultados: list[dict[str, Any]] = dados["resultados"]
    if dados.get("total") != len(resultados):
        raise FonteInvalida(f"total {dados.get('total')} ≠ {len(resultados)} resultados")
    documentos: list[Documento] = []
    for item in resultados:
        if item.get("orgao") != config.orgao or item.get("especie") != config.especie_pangea:
            raise FonteInvalida(f"documento de outro órgão ou espécie: {item.get('titulo')!r}")
        tese = _texto(item.get("tese"))
        if config.especie_pangea in ESPECIES_TEMA:
            tipo, texto = ("TESE", tese) if tese else ("QUESTAO", _texto(item.get("questao")))
        else:
            tipo, texto = "ENUNCIADO", tese
        situacao = str(item.get("situacao") or "").strip() or SITUACAO_VAZIA
        documentos.append(Documento(str(item.get("numero", "")), situacao, tipo, texto, item))
    return documentos


def _sem_espacos(texto: str) -> str:
    return re.sub(r"[\s\xa0]+", " ", texto).strip()


def _texto_oficial(conexao: sqlite3.Connection, pasta: Path, external_id: str) -> str | None:
    linha = conexao.execute(
        "SELECT caminho_txt FROM versao_enunciado WHERE external_id = ? ORDER BY id DESC LIMIT 1",
        (external_id,),
    ).fetchone()
    if linha is None:
        return None
    return (pasta / str(linha[0])).read_bytes().decode("utf-8")


def _registrar_fonte(conexao: sqlite3.Connection, config: ConfigPangea) -> None:
    enderecos = json.dumps({"pesquisa": URL_PESQUISA, "filtro": config.filtro()["filtro"]})
    vigente = mais_recente(conexao, "fonte", "fonte_id", config.fonte_id)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.pangea",
            config.fonte_id,
            config.tribunal,
            f"{ORIGEM} — {config.orgao} {config.especie_pangea}",
            "JSON",
            enderecos,
            json.dumps({"robots_txt": True, "sessao": False, "login": False}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def _impressao(*partes: str) -> str:
    return "sha256:" + hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def _pesquisar(cliente: ClienteHttp, config: ConfigPangea) -> httpx.Response:
    resposta = cliente.postar_json(URL_PESQUISA, config.filtro())
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PESQUISA}: HTTP {resposta.status_code}")
    return resposta


def _campos(documento: Documento) -> dict[str, Any]:
    bruto = {k: v for k, v in documento.bruto.items() if k != "highlight"}
    return {
        "origem": ORIGEM,
        "documento_pangea": bruto,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    config: ConfigPangea,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta (ou só confere, se houver fonte oficial) os documentos de um órgão e espécie."""
    _registrar_fonte(conexao, config)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, config.fonte_id)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    divergentes: list[str] = []
    try:
        resposta = _pesquisar(cliente, config)
        captura = guardar(conexao, pasta_dados, config.fonte_id, URL_PESQUISA, resposta, exec_id)
        conexao.commit()
        documentos = ler_resposta(resposta.json(), config)
        registro.conferir_estrutura(
            conexao,
            config.fonte_id,
            exec_id,
            {f"campo:{k}" for d in documentos for k in d.bruto if k != "highlight"},
            len(documentos),
            captura.id,
        )
        for posicao, documento in enumerate(documentos, start=1):
            contagens["documentos_lidos"] += 1
            try:
                numero = normalizar_numero(documento.numero)
                external_id = formar(config.tribunal, config.especie, numero)
            except ValueError as erro:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": str(erro), "numero": documento.numero},
                    exec_id,
                    fonte_id=config.fonte_id,
                    posicao=posicao,
                    impressao_item=_impressao(documento.numero, documento.texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            if numero.isdigit():
                vistos.add(int(numero))
            situacoes[documento.situacao] += 1
            if config.fonte_oficial is not None:
                oficial = _texto_oficial(conexao, pasta_dados, external_id)
                if oficial is None or _sem_espacos(oficial) in _sem_espacos(documento.texto):
                    contagens["conferidos_iguais" if oficial else "sem_oficial"] += 1
                    continue
                divergentes.append(external_id)
                ja = conexao.execute(
                    "SELECT 1 FROM evento WHERE tipo_evento = 'DIVERGENCIA' AND external_id = ?"
                    " AND fonte_id = ? AND json_extract(dados_json, '$.sha256_pangea') = ?",
                    (external_id, config.fonte_id, _impressao(documento.texto)),
                ).fetchone()
                if ja is None:
                    registro.gravar_evento(
                        conexao,
                        "DIVERGENCIA",
                        {
                            "motivo": "texto oficial não contido no texto do Pangea",
                            "fonte_oficial": config.fonte_oficial,
                            "texto_pangea": documento.texto,
                            "sha256_pangea": _impressao(documento.texto),
                        },
                        exec_id,
                        external_id=external_id,
                        fonte_id=config.fonte_id,
                        captura_id=captura.id,
                    )
                    contagens["divergencias_novas"] += 1
                continue
            enunciado = registro.Enunciado(
                external_id, config.tribunal, config.especie, None, numero, config.fonte_id
            )
            if documento.texto:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    documento.texto,
                    documento.tipo_texto,
                    _campos(documento),
                    captura.id,
                    exec_id,
                    situacao=documento.situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura.id, exec_id, situacao=documento.situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos: list[int] = []
        if config.fonte_oficial is None:
            saltos = registro.registrar_saltos(
                conexao,
                config.tribunal,
                config.especie,
                vistos,
                f"não aparece no Pangea ({config.orgao} {config.especie_pangea})",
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
        "url": URL_PESQUISA,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
        "divergencias": divergentes,
    }


def inspecionar(cliente: ClienteHttp, config: ConfigPangea) -> dict[str, Any]:
    """Pesquisa e mostra totais e três documentos, sem gravar no banco."""
    documentos = ler_resposta(_pesquisar(cliente, config).json(), config)
    return {
        "fonte_id": config.fonte_id,
        "documentos": len(documentos),
        "situacoes": dict(Counter(d.situacao for d in documentos)),
        "tipos": dict(Counter(d.tipo_texto for d in documentos)),
        "exemplos": [{"numero": d.numero, "texto": d.texto[:300]} for d in documentos[:3]],
    }
