"""Fonte: teses de repercussão geral do STF (JSON oficial da página ``teses.asp``).

A página ``repercussaogeral/teses.asp`` carrega as teses por
``POST retornartesesrepercussaogeral.asp`` com ``tipo=com`` ou ``tipo=sem`` (o
``data-tipo`` dos botões da página). O texto é ``descricaoTese`` exatamente como está.
Temas sem tese não aparecem nessa fonte e ficam como salto de numeração.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

FONTE_ID = "stf-repercussao-geral"
TRIBUNAL = "STF"
ESPECIE = "TEMA_RG"
MODULO = "coleta"
URL_PAGINA = "https://portal.stf.jus.br/repercussaogeral/teses.asp"
URL_DADOS = "https://portal.stf.jus.br/repercussaogeral/retornartesesrepercussaogeral.asp"
LISTAS = {
    "com": "Com repercussão geral (lista de teses)",
    "sem": "Sem repercussão geral (lista de teses)",
}
CAMPOS_OBRIGATORIOS = frozenset({"numeroTema", "descricaoTese"})
CAMPO_TEXTO = "descricaoTese"
TEXTO_TIPO = "TESE"
METODO_TEXTO = "json_campo"
EXPLICACAO_SALTO = "não aparece em teses de repercussão geral (com e sem)"
_ULTIMA = re.compile(r'<div id="ultima-atualizacao">(.*?)</div>', re.S)


class FonteInvalida(RuntimeError):
    """A resposta não tem o formato esperado; a coleta para sem adivinhar."""


def url_da_lista(tipo: str) -> str:
    """Endereço registrado na captura; o ``tipo`` vai no corpo do POST."""
    return f"{URL_DADOS}?tipo={tipo}"


def ultima_atualizacao(html: str) -> str | None:
    """Valor literal de "Última Atualização" da página, sem o rótulo."""
    achado = _ULTIMA.search(html)
    if achado is None:
        return None
    texto = " ".join(texto_html_v1(achado.group(1)).split())
    return texto.removeprefix("Última Atualização:").strip() or None


def ler_lista(conteudo: str) -> list[dict[str, Any]]:
    """Itens do JSON; cada um precisa de ``numeroTema`` e ``descricaoTese``."""
    try:
        dados = json.loads(conteudo)
    except json.JSONDecodeError as erro:
        raise FonteInvalida(f"resposta não é JSON: {erro}") from erro
    if not isinstance(dados, list) or not all(isinstance(i, dict) for i in dados):
        raise FonteInvalida("JSON não é uma lista de objetos")
    for item in dados:
        if not CAMPOS_OBRIGATORIOS <= set(item):
            raise FonteInvalida(f"item sem {sorted(CAMPOS_OBRIGATORIOS)}: {item}")
    return dados


def _impressao(item: dict[str, Any]) -> str:
    serial = json.dumps(item, ensure_ascii=False, sort_keys=True)
    return "sha256:" + hashlib.sha256(serial.encode("utf-8")).hexdigest()


def _obter(cliente: ClienteHttp, url: str, dados: dict[str, str] | None = None) -> httpx.Response:
    resposta = cliente.obter(url) if dados is None else cliente.postar(url, dados)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"pagina": URL_PAGINA, "dados_post": URL_DADOS, "tipos": list(LISTAS)})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.stf_repercussao_geral",
            FONTE_ID,
            TRIBUNAL,
            "STF — teses de repercussão geral (JSON da página teses.asp)",
            "JSON",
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
    hoje: date | None = None,
) -> dict[str, Any]:
    """Coleta as teses com e sem repercussão geral."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    erros: list[dict[str, Any]] = []
    try:
        pagina = _obter(cliente, URL_PAGINA)
        guardar(conexao, pasta_dados, FONTE_ID, URL_PAGINA, pagina, exec_id)
        atualizacao = ultima_atualizacao(pagina.text)
        vistos: dict[str, str] = {}
        numeros: set[int] = set()
        for tipo, situacao in LISTAS.items():
            resposta = _obter(cliente, URL_DADOS, {"tipo": tipo})
            captura = guardar(conexao, pasta_dados, FONTE_ID, url_da_lista(tipo), resposta, exec_id)
            itens = ler_lista(captura.conteudo.decode("utf-8"))
            registro.conferir_estrutura(
                conexao,
                FONTE_ID,
                exec_id,
                {f"campo:{k}" for item in itens for k in item},
                len(itens),
                captura.id,
                parte=tipo,
            )
            contagens[f"itens_{tipo}"] = len(itens)
            for item in itens:
                numero = str(item["numeroTema"])
                texto = item[CAMPO_TEXTO]
                motivo: str | None = None
                tipo_evento = "QUEBRA_COLETA"
                dados_extra: dict[str, Any] = {}
                if not numero.isdigit():
                    motivo = f"numeroTema não numérico: {numero!r}"
                elif numero in vistos:
                    tipo_evento = "DUPLICIDADE"
                    motivo = f"tema repetido: {numero}"
                    dados_extra = {"lista_mantida": vistos[numero], "lista": tipo}
                elif not isinstance(texto, str) or not texto.strip():
                    motivo = "descricaoTese vazia"
                if motivo is not None:
                    contagens["itens_com_erro"] += 1
                    erros.append({"tema": numero, "motivo": motivo})
                    if numero.isdigit():
                        numeros.add(int(numero))
                    if registro.registrar_rejeicao(
                        conexao,
                        tipo_evento,
                        {"motivo": motivo, "item": item, **dados_extra},
                        exec_id,
                        fonte_id=FONTE_ID,
                        posicao=int(numero) if numero.isdigit() else 0,
                        impressao_item=_impressao(item),
                        captura_id=captura.id,
                    ):
                        contagens["eventos_erro_novos"] += 1
                    continue
                vistos[numero] = tipo
                numeros.add(int(numero))
                situacoes[situacao] += 1
                external_id = formar(TRIBUNAL, ESPECIE, numero)
                campos = {k: v for k, v in item.items() if k != CAMPO_TEXTO}
                campos.update(
                    {
                        "lista": tipo,
                        "Última Atualização": atualizacao,
                        "metodo_texto": METODO_TEXTO,
                    }
                )
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    registro.Enunciado(
                        external_id,
                        TRIBUNAL,
                        ESPECIE,
                        None,
                        external_id.rsplit(":", 1)[1],
                        FONTE_ID,
                    ),
                    texto,
                    TEXTO_TIPO,
                    campos,
                    captura.id,
                    exec_id,
                    situacao=situacao,
                )
                contagens["enunciados_novos"] += int(resultado.novo_enunciado)
                contagens["versoes_novas"] += int(resultado.nova_versao)
                contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            numeros,
            EXPLICACAO_SALTO,
            (hoje or date.today()).isoformat(),
            "fontes.stf_repercussao_geral",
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
        "url": URL_DADOS,
        "ultima_atualizacao": atualizacao,
        "maior_numero": max(numeros) if numeros else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "saltos_novos": saltos,
        "erros": erros,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a página e as duas listas, sem gravar no banco."""
    atualizacao = ultima_atualizacao(_obter(cliente, URL_PAGINA).text)
    relatorio: dict[str, Any] = {"ultima_atualizacao": atualizacao, "listas": {}}
    numeros: set[int] = set()
    for tipo in LISTAS:
        itens = ler_lista(_obter(cliente, URL_DADOS, {"tipo": tipo}).text)
        nums = {int(i["numeroTema"]) for i in itens if str(i["numeroTema"]).isdigit()}
        numeros |= nums
        relatorio["listas"][tipo] = {
            "itens": len(itens),
            "campos": sorted({k for i in itens for k in i}),
            "maior_numero": max(nums) if nums else None,
            "exemplos": itens[:3],
        }
    maior = max(numeros) if numeros else 0
    relatorio["maior_numero"] = maior
    relatorio["ausentes"] = [n for n in range(1, maior + 1) if n not in numeros]
    return relatorio
