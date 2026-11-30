# copiado de jurimetria_comum/llm/json_reparo.py v0.1 em 2026-11-28 para claw_precedentes — não editar sem registrar divergência no CHANGELOG do projeto
# jurimetria_comum/llm/json_reparo.py — v0.1
"""Extração e reparo conservador de JSON em respostas de LLM."""

import json


def _varrer(texto: str, inicio: int) -> int | None:
    """Posição do fecho do objeto aberto em `inicio`, ou None se não balanceia."""
    profundidade = 0
    em_texto = False
    escapado = False
    for i in range(inicio, len(texto)):
        c = texto[i]
        if em_texto:
            if escapado:
                escapado = False
            elif c == "\\":
                escapado = True
            elif c == '"':
                em_texto = False
        elif c == '"':
            em_texto = True
        elif c == "{":
            profundidade += 1
        elif c == "}":
            profundidade -= 1
            if profundidade == 0:
                return i
    return None


def extrair_json(resposta: str) -> str | None:
    """Devolve o primeiro objeto JSON balanceado, ignorando cercas de código e prosa."""
    inicio = resposta.find("{")
    if inicio == -1:
        return None
    fim = _varrer(resposta, inicio)
    return None if fim is None else resposta[inicio : fim + 1]


def _tirar_virgula_final(saida: list[str]) -> None:
    i = len(saida) - 1
    while i >= 0 and saida[i].isspace():
        i -= 1
    if i >= 0 and saida[i] == ",":
        del saida[i]


def _ler_texto(texto: str, i: int) -> tuple[str, int] | None:
    """Lê o texto entre aspas que abre em `i`; devolve a versão com aspas duplas e o fim."""
    aspa = texto[i]
    miolo: list[str] = []
    j = i + 1
    while j < len(texto):
        c = texto[j]
        if c == "\\" and j + 1 < len(texto):
            proximo = texto[j + 1]
            if aspa == "'" and proximo == "'":
                miolo.append("'")
            else:
                miolo.append(c + proximo)
            j += 2
            continue
        if c == aspa:
            return '"' + "".join(miolo) + '"', j + 1
        miolo.append('\\"' if c == '"' else c)
        j += 1
    return None


def reparar(texto: str) -> str:
    """Remove vírgula final, troca aspas simples por duplas e fecha chaves abertas."""
    saida: list[str] = []
    pilha: list[str] = []
    i = 0
    while i < len(texto):
        c = texto[i]
        if c in "\"'":
            lido = _ler_texto(texto, i)
            if lido is None:
                saida.append(texto[i:])
                return "".join(saida)
            saida.append(lido[0])
            i = lido[1]
            continue
        if c in "{[":
            pilha.append("}" if c == "{" else "]")
        elif c in "}]":
            _tirar_virgula_final(saida)
            if pilha and pilha[-1] == c:
                pilha.pop()
        saida.append(c)
        i += 1
    _tirar_virgula_final(saida)
    saida.extend(reversed(pilha))
    return "".join(saida)


def carregar(resposta: str) -> dict[str, object] | None:
    """Extrai, repara se preciso e carrega o objeto JSON; None se não houver."""
    candidato = extrair_json(resposta)
    if candidato is None:
        inicio = resposta.find("{")
        if inicio == -1:
            return None
        candidato = resposta[inicio:]
    for tentativa in (candidato, reparar(candidato)):
        try:
            valor = json.loads(tentativa)
        except json.JSONDecodeError:
            continue
        return valor if isinstance(valor, dict) else None
    return None
