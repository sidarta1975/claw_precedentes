"""Fonte: súmulas do TJCE pelo PDF oficial comentado (``SUMULAS-<ano>.pdf``, Comissão de Regimento).

O PDF traz capa, apresentação, sumário e, para cada súmula, uma seção "Súmula <n>" com o
verbete e, em seguida, precedentes, referências legislativas, aplicação no TJCE,
jurisprudência das cortes superiores e observação da Comissão.

Regra própria do site (``tjce_v1``, decisão 2 do dono de 2026-12-01, opção c), sobre o texto
de cada página pelo ``pypdf`` (``pdf_pypdf_v1``), aplicada igual a todas as súmulas:

- páginas sem camada de texto (a capa é só imagem) só são aceitas antes da primeira súmula;
- título: linha que é só "Súmula <n>" (as linhas do sumário têm pontilhado e não contam);
- as linhas de cabeçalho ("COMISSÃO DE REGIMENTO, LEGISLAÇÃO E JURISPRUDÊNCIA", "SÚMULAS DO
  TRIBUNAL DE JUSTIÇA DO ESTADO DO CEARÁ") e a linha final que é só o número da página saem;
- o verbete são as linhas depois do título até a primeira linha que começa por
  "Precedente(s)", "Referência(s)", "Observação", "Aplicação da Súmula", "Jurisprudência" ou
  "Temas correlatos",
  ou até o próximo título; as linhas ficam como o ``pypdf`` as entrega, juntadas com ``\\n``;
- marca de situação: parêntese no começo do verbete que começa por "(Cancelada" ou
  "(CANCELADA" (e o ponto que às vezes a segue) sai do texto e vira a situação (literal, com
  as quebras trocadas por espaço);
- o parêntese final de aprovação ("(Aprovada em …)") faz parte do verbete publicado e fica.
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
from claw_precedentes.extracao_html import aparar_pontas
from claw_precedentes.extracao_pdf import textos_das_paginas, versao_pypdf
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TJCE"
ESPECIE = "SUMULA"
MODULO = "coleta"
FONTE_ID = "tjce-sumulas"
URL_PAGINA = "https://www.tjce.jus.br/nugepnac/"
TEXTO_TIPO = "ENUNCIADO"
METODO_TEXTO = "pdf_pypdf_v1+tjce_v1"
SEM_MARCA = "Sem marca de situação no PDF de súmulas do TJCE"
DESCRICAO = "TJCE — súmulas pelo PDF oficial comentado (link 'Súmulas' do portal)"

_CABECALHOS = {
    "COMISSÃO DE REGIMENTO, LEGISLAÇÃO E JURISPRUDÊNCIA",
    "SÚMULAS DO TRIBUNAL DE JUSTIÇA DO ESTADO DO CEARÁ",
}
_TITULO = re.compile(r"^\s*Súmula\s+(\d+)\s*$")
_FIM = re.compile(
    r"^\s*(Precedentes?\b|Refer[êe]ncias?\b|Observa[çc][ãa]o|Aplica[çc][ãa]o\s+da\s+S[úu]mula"
    r"|Jurisprud[êe]ncia|Temas\s+correlatos)"
)
_MARCA = re.compile(r"\A\s*(\((?:Cancelad|CANCELAD)[^()]*\))\.?\s*")
_PDF = re.compile(r'href="([^"]*SUMULAS-\d{4}\.pdf)"', re.I)


class FonteInvalida(RuntimeError):
    """A página ou o PDF não têm a estrutura esperada; a coleta para sem adivinhar."""


@dataclass
class SumulaLida:
    """Súmula lida do PDF."""

    posicao: int
    numero: int
    pagina: int
    linhas: list[str] = field(default_factory=list)
    fim: str | None = None

    @property
    def marca_e_texto(self) -> tuple[str | None, str]:
        """Marca de situação (se houver) e verbete sem ela."""
        bruto = aparar_pontas("\n".join(self.linhas))
        achado = _MARCA.match(bruto)
        if achado is None:
            return None, bruto
        marca = re.sub(r"\s+", " ", achado.group(1)).strip()
        return marca, aparar_pontas(bruto[achado.end() :])


def ler_pdf(paginas: list[str]) -> list[SumulaLida]:
    """Súmulas na ordem do PDF."""
    sumulas: list[SumulaLida] = []
    atual: SumulaLida | None = None
    for indice, pagina in enumerate(paginas, start=1):
        if not pagina.strip():
            if sumulas:
                raise FonteInvalida(f"página {indice} sem camada de texto no meio das súmulas")
            continue
        linhas = pagina.split("\n")
        while linhas and not linhas[-1].strip():
            linhas.pop()
        if linhas and re.fullmatch(r"\s*\d+\s*", linhas[-1]):
            linhas.pop()
        for linha in linhas:
            if linha.strip() in _CABECALHOS:
                continue
            titulo = _TITULO.match(linha)
            if titulo is not None:
                atual = SumulaLida(len(sumulas) + 1, int(titulo.group(1)), indice)
                sumulas.append(atual)
                continue
            if atual is None or atual.fim is not None:
                continue
            if _FIM.match(linha):
                atual.fim = linha.strip()
                continue
            atual.linhas.append(linha)
    if not sumulas:
        raise FonteInvalida("PDF sem nenhum título 'Súmula <n>'")
    return sumulas


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def endereco_pdf(html: str) -> str:
    """Endereço do PDF de súmulas ligado na página (um único esperado)."""
    links = sorted(set(_PDF.findall(html)))
    if len(links) != 1:
        raise FonteInvalida(f"esperado 1 link 'SUMULAS-<ano>.pdf', achados {len(links)}")
    endereco: str = links[0]
    return endereco


def _registrar_fonte(conexao: sqlite3.Connection, url_pdf: str) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA, "pdf": url_pdf})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tjce_sumulas",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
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


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todas as súmulas do PDF (dois pedidos: página e PDF)."""
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    vistos: set[int] = set()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    try:
        pagina = _obter(cliente, URL_PAGINA)
        guardar(conexao, pasta_dados, FONTE_ID, URL_PAGINA, pagina, exec_id)
        url_pdf = endereco_pdf(pagina.text)
        _registrar_fonte(conexao, url_pdf)
        conexao.commit()
        resposta = _obter(cliente, url_pdf)
        captura = guardar(conexao, pasta_dados, FONTE_ID, url_pdf, resposta, exec_id)
        conexao.commit()
        sumulas = ler_pdf(textos_das_paginas(captura.conteudo, permitir_vazias=True))
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {"pdf:titulo-sumula", "pdf:tjce_v1"},
            len(sumulas),
            captura.id,
        )
        for sumula in sumulas:
            marca, texto = sumula.marca_e_texto
            if sumula.numero in vistos or not texto:
                contagens["itens_com_erro"] += 1
                tipo = "DUPLICIDADE" if sumula.numero in vistos else "QUEBRA_COLETA"
                if registro.registrar_rejeicao(
                    conexao,
                    tipo,
                    {"motivo": f"súmula {sumula.numero} repetida ou sem verbete", "texto": texto},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=sumula.posicao,
                    impressao_item=_impressao(str(sumula.numero), texto),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
                continue
            vistos.add(sumula.numero)
            situacao = marca or SEM_MARCA
            situacoes[situacao[:40]] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(sumula.numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(sumula.numero), FONTE_ID
            )
            campos = {
                "marca_situacao": marca,
                "pagina_pdf": sumula.pagina,
                "fim_do_verbete": sumula.fim,
                "url_pdf": url_pdf,
                "metodo_texto": METODO_TEXTO,
                "versao_pypdf": versao_pypdf(),
            }
            resultado = registro.registrar_versao(
                conexao,
                pasta_dados,
                enunciado,
                texto,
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
            TRIBUNAL,
            ESPECIE,
            vistos,
            "não aparece no PDF de súmulas do TJCE",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": url_pdf,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a página e o PDF e mostra totais e três súmulas, sem gravar no banco."""
    url_pdf = endereco_pdf(_obter(cliente, URL_PAGINA).text)
    sumulas = ler_pdf(textos_das_paginas(_obter(cliente, url_pdf).content, permitir_vazias=True))
    numeros = [s.numero for s in sumulas]
    return {
        "url": url_pdf,
        "sumulas": len(sumulas),
        "ausentes": [n for n in range(1, max(numeros) + 1) if n not in numeros],
        "repetidas": [n for n, q in Counter(numeros).items() if q > 1],
        "sem_fim": [s.numero for s in sumulas if s.fim is None],
        "exemplos": [{"numero": s.numero, "texto": s.marca_e_texto[1][:300]} for s in sumulas[:3]],
    }
