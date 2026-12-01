"""Fonte: IRDR do TJPR pela página "IRDRs admitidos (todos)" (``/nugep-irdr-admitidos``).

Regra própria do site (``tjpr_v1``, aprovada pelo dono em 2026-12-01, opção c), aplicada
igual a todos os itens:

- cada parágrafo é lido por ``html_v1`` (``<br>`` vira quebra), com espaços repetidos e
  U+00A0 do mesmo parágrafo reduzidos a um espaço só para a leitura dos rótulos;
- um item começa no parágrafo com link cujo texto é "IRDR <n> - <SITUAÇÃO>"; a situação
  literal é o que vem depois do traço;
- rótulos: parágrafo que começa por "Tese fixada:", "Questão (ora) submetida a julgamento:"
  ou "Decisão (do TJPR):", sozinho ou seguido do texto na mesma linha;
- o conteúdo de um rótulo são os parágrafos seguintes até: outro rótulo; parágrafo em
  vermelho (``#ff0000``); parágrafo que começa por "NPU", "Número físico" ou "Obs"; ou
  parágrafo que é só uma frase de situação ("Em andamento", "Transitado em julgado",
  "Mérito julgado", "Cancelado", com ou sem ponto);
- texto: o conteúdo de "Tese fixada" (``TESE``); sem ele, o de "Questão submetida"
  (``QUESTAO``); sem os dois, sem texto. Os parágrafos de um mesmo campo são juntados com
  ``\\n``. O bloco inteiro do item, literal, vai para ``campos_fonte_json.bloco``.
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
from claw_precedentes.extracao_html import METODO_HTML, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TJPR"
ESPECIE = "IRDR"
MODULO = "coleta"
FONTE_ID = "tjpr-irdr"
URL_PAGINA = "https://www.tjpr.jus.br/nugep-irdr-admitidos"
METODO_TEXTO = f"{METODO_HTML}+tjpr_v1"
DESCRICAO = "TJPR — IRDR pela página de IRDRs admitidos (regra tjpr_v1)"

_PARAGRAFO = re.compile(r"(?is)<p\b[^>]*>(.*?)</p>")
_CABECALHO = re.compile(r"^IRDR\s+(\d+)\s*[-–]\s*(.+)$", re.S)
_ROTULO = re.compile(
    r"^(Tese [Ff]ixada|Quest[ãa]o (?:ora )?submetida a julgamento|Decis[ãa]o(?: do TJPR)?)"
    r"\s*:\s*(.*)$",
    re.S,
)
_FIM = re.compile(r"^(NPU|Número físico|Obs\b)", re.I)
_SITUACAO_SOLTA = re.compile(
    r"^(em andamento|transitado em julgado|mérito julgado|cancelado)\.?$", re.I
)


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass
class Item:
    """IRDR lido da página."""

    numero: int
    situacao: str
    campos: dict[str, list[str]] = field(default_factory=dict)
    bloco: list[str] = field(default_factory=list)

    def campo(self, prefixo: str) -> str:
        """Conteúdo do primeiro campo cujo rótulo começa por ``prefixo`` (sem caixa)."""
        for rotulo, partes in self.campos.items():
            if rotulo.lower().startswith(prefixo):
                return "\n".join(partes)
        return ""

    @property
    def tipo_e_texto(self) -> tuple[str, str]:
        """(``TESE``, tese), (``QUESTAO``, questão) ou (``""``, ``""``)."""
        tese = self.campo("tese")
        if tese:
            return "TESE", tese
        questao = self.campo("quest")
        return ("QUESTAO", questao) if questao else ("", "")


def _ler(fragmento: str) -> str:
    texto = texto_html_v1(fragmento)
    return re.sub(r"[ \t\xa0]+", " ", texto).strip(" \t\r\n")


def ler_pagina(fonte: str) -> list[Item]:
    """Itens da página, na ordem em que aparecem."""
    itens: list[Item] = []
    atual: Item | None = None
    rotulo: str | None = None
    for bruto in _PARAGRAFO.findall(fonte):
        texto = _ler(bruto)
        cabecalho = _CABECALHO.match(texto)
        if cabecalho is not None and "<a " in bruto:
            atual = Item(int(cabecalho.group(1)), cabecalho.group(2).strip())
            atual.bloco.append(texto)
            itens.append(atual)
            rotulo = None
            continue
        if atual is None or not texto:
            continue
        atual.bloco.append(texto)
        achado = _ROTULO.match(texto)
        if achado is not None:
            rotulo = achado.group(1)
            atual.campos[rotulo] = [achado.group(2)] if achado.group(2) else []
            continue
        if "#ff0000" in bruto.lower() or _FIM.match(texto) or _SITUACAO_SOLTA.match(texto):
            rotulo = None
            continue
        if rotulo is not None:
            atual.campos[rotulo].append(texto)
    if not itens:
        raise FonteInvalida("página sem item 'IRDR <n> - <situação>'")
    return itens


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
            "fontes.tjpr_irdr",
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
    """Coleta todos os IRDR da página (um único pedido)."""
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
        lidos = ler_pagina(resposta.text)
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {f"rotulo:{r}" for i in lidos for r in i.campos},
            len(lidos),
            captura.id,
        )
        for posicao, item in enumerate(lidos, start=1):
            if item.numero in vistos:
                contagens["itens_com_erro"] += 1
                impressao = hashlib.sha256("\n".join(item.bloco).encode("utf-8")).hexdigest()
                if registro.registrar_rejeicao(
                    conexao,
                    "DUPLICIDADE",
                    {"motivo": f"IRDR repetido na página: {item.numero}"},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=posicao,
                    impressao_item=f"sha256:{impressao}",
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(item.numero)
            situacoes[item.situacao] += 1
            tipo, texto = item.tipo_e_texto
            external_id = formar(TRIBUNAL, ESPECIE, str(item.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(item.numero), FONTE_ID
            )
            campos = {
                "bloco": item.bloco,
                "campos": item.campos,
                "url_pagina": URL_PAGINA,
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
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            vistos,
            "não aparece na página de IRDRs admitidos do TJPR",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["temas_lidos"] = len(vistos)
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
    """Lê a página e mostra totais e três itens, sem gravar no banco."""
    itens = ler_pagina(_obter(cliente).text)
    return {
        "url": URL_PAGINA,
        "itens": len(itens),
        "tipos": dict(Counter(i.tipo_e_texto[0] or "sem texto" for i in itens)),
        "exemplos": [
            {"numero": i.numero, "situacao": i.situacao, "texto": i.tipo_e_texto[1][:300]}
            for i in itens[:3]
        ],
    }
