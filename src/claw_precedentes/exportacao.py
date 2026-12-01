"""Exportação canônica (contrato 1.0) e exportação no formato do ``pandora_96`` (brief 029).

A exportação só lê o banco; a única escrita é a linha de ``entrega`` que registra o que foi
entregue. Versões marcadas com ``REVISAO_HUMANA`` "erro de extração corrigido" ficam fora do
texto vigente e do histórico.

Contrato canônico: ``docs/contrato_exportacao_v1.md``. Formato do ``pandora_96``: plano,
anexo A (um TXT por versão de enunciado, com cabeçalho YAML, na pasta ``raw/legal_case``).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from claw_precedentes.banco.conexao import agora_utc
from claw_precedentes.vocabulario import (
    ValorForaDoVocabulario,
    converter_especie,
    familia_do_tribunal,
    ler_json,
)

CONTRATO_VERSAO = "1.0"
EXTERNAL_SOURCE = "claw_precedentes"
FERRAMENTA = "claw_precedentes.exportacao"
MOTIVO_ERRO = "erro de extração corrigido"

TITULOS: dict[str, str] = {
    "SUMULA": "Súmula {n} do {t}",
    "SUMULA_VINCULANTE": "Súmula Vinculante {n} do {t}",
    "TEMA_RG": "Tema {n} de repercussão geral do {t}",
    "TEMA_REPETITIVO": "Tema repetitivo {n} do {t}",
    "IRDR": "IRDR {n} do {t}",
    "IAC": "IAC {n} do {t}",
    "SIRDR": "SIRDR {n} do {t}",
    "PUIL": "PUIL {n} do {t}",
    "CONTROVERSIA": "Controvérsia {n} do {t}",
    "OJ": "OJ {n} da {o} do {t}",
    "PRECEDENTE_NORMATIVO": "Precedente Normativo {n} do {t}",
    "TESE": "Tese {n} do {t}",
    "ENUNCIADO": "Enunciado {n} ({o}) do {t}",
}


class ExportacaoRecusada(RuntimeError):
    """A exportação não pode ser gerada (destino já existe)."""


@dataclass(frozen=True)
class Resultado:
    """Caminho gerado e contagens."""

    caminho: Path
    contagens: dict[str, Any]


def _titulo(especie: str, numero: str | None, tribunal: str, orgao: str | None) -> str:
    modelo = TITULOS.get(especie, especie.replace("_", " ").title() + " {n} do {t}")
    return modelo.format(n=numero or "sem número", t=tribunal, o=orgao or "")


def _versoes_erradas(conexao: sqlite3.Connection) -> set[int]:
    erradas: set[int] = set()
    for (dados,) in conexao.execute(
        "SELECT dados_json FROM evento WHERE tipo_evento = 'REVISAO_HUMANA'"
    ):
        conteudo = json.loads(dados)
        if conteudo.get("motivo") == MOTIVO_ERRO and conteudo.get("versao_id_errada"):
            erradas.add(int(conteudo["versao_id_errada"]))
    return erradas


def _nivel_padrao() -> str:
    return str(ler_json("certificacao")["padrao_coletado"])


def linhas_canonicas(conexao: sqlite3.Connection, pasta_dados: Path) -> Iterator[dict[str, Any]]:
    """Um dicionário por enunciado, no contrato canônico 1.0, em ordem de ``external_id``."""
    erradas = _versoes_erradas(conexao)
    nivel = _nivel_padrao()
    versoes: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for linha in conexao.execute(
        "SELECT v.id, v.criado_em, v.external_id, v.captura_id, v.sha256_texto, v.texto_tipo,"
        " v.caminho_txt, v.campos_fonte_json, c.url, c.criado_em AS capturado_em,"
        " c.sha256_bytes, c.fonte_id FROM versao_enunciado v"
        " JOIN captura c ON c.id = v.captura_id ORDER BY v.id"
    ):
        versoes[linha["external_id"]].append(linha)
    eventos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for linha in conexao.execute(
        "SELECT id, criado_em, external_id, fonte_id, tipo_evento, dados_json, captura_id"
        " FROM evento WHERE external_id IS NOT NULL ORDER BY criado_em, id"
    ):
        eventos[linha["external_id"]].append(
            {
                "id": linha["id"],
                "criado_em": linha["criado_em"],
                "tipo": linha["tipo_evento"],
                "fonte_id": linha["fonte_id"],
                "captura_id": linha["captura_id"],
                "dados": json.loads(linha["dados_json"]),
            }
        )
    for enunciado in conexao.execute(
        "SELECT external_id, court_name, especie, orgao, numero FROM enunciado ORDER BY external_id"
    ):
        ext = enunciado["external_id"]
        validas = [v for v in versoes.get(ext, []) if v["id"] not in erradas]
        situacao: dict[str, Any] = {"literal": None, "convertida": None, "data": None}
        for evento in eventos.get(ext, []):
            if evento["tipo"] in ("COLETA", "MUDANCA_SITUACAO"):
                dados = evento["dados"]
                situacao = {
                    "literal": dados.get("situacao", dados.get("situacao_nova")),
                    "convertida": dados.get("situacao_convertida"),
                    "data": evento["criado_em"],
                }
        vigente = validas[-1] if validas else None
        texto = None
        if vigente is not None:
            texto = (pasta_dados / vigente["caminho_txt"]).read_bytes().decode("utf-8")
        familia = familia_do_tribunal(enunciado["court_name"])
        try:
            conversao = converter_especie(enunciado["especie"], familia)
            pandora: dict[str, Any] = {
                "legal_case_type": conversao.legal_case_type,
                "precedent_hierarchy": conversao.precedent_hierarchy,
                "motivo": conversao.motivo,
            }
        except ValorForaDoVocabulario as erro:
            pandora = {"legal_case_type": None, "precedent_hierarchy": None, "motivo": str(erro)}
        perdas = [
            {"campo": campo, "motivo": pandora["motivo"]}
            for campo in ("legal_case_type", "precedent_hierarchy")
            if pandora[campo] is None
        ]
        if situacao["literal"] is not None and situacao["convertida"] is None:
            perdas.append(
                {"campo": "precedent_status", "motivo": "situação sem conversão na tabela fixa"}
            )
        if texto is None:
            perdas.append({"campo": "main_text", "motivo": "a fonte mostra o enunciado sem texto"})
        yield {
            "contrato_versao": CONTRATO_VERSAO,
            "external_id": ext,
            "court_name": enunciado["court_name"],
            "especie": enunciado["especie"],
            "orgao": enunciado["orgao"],
            "numero": enunciado["numero"],
            "document_title": _titulo(
                enunciado["especie"],
                enunciado["numero"],
                enunciado["court_name"],
                enunciado["orgao"],
            ),
            "texto": texto,
            "texto_tipo": vigente["texto_tipo"] if vigente else None,
            "sha256_texto": vigente["sha256_texto"] if vigente else None,
            "versoes": [
                {
                    "versao_id": v["id"],
                    "criado_em": v["criado_em"],
                    "texto_tipo": v["texto_tipo"],
                    "sha256_texto": v["sha256_texto"],
                    "caminho_txt": v["caminho_txt"],
                    "captura_id": v["captura_id"],
                }
                for v in validas
            ],
            "situacao": situacao,
            "campos_fonte": json.loads(vigente["campos_fonte_json"]) if vigente else None,
            "origem": (
                {
                    "fonte_id": vigente["fonte_id"],
                    "url": vigente["url"],
                    "capturado_em": vigente["capturado_em"],
                    "sha256_bytes": vigente["sha256_bytes"],
                }
                if vigente
                else None
            ),
            "nivel_certificacao": nivel,
            "pandora": pandora,
            "perdas": perdas,
            "eventos": eventos.get(ext, []),
        }


def _registrar_entrega(
    conexao: sqlite3.Connection,
    consumidor: str,
    conteudo: dict[str, Any],
    caminho: Path,
    pasta_dados: Path,
) -> None:
    conexao.execute(
        "INSERT INTO entrega (criado_em, ferramenta, consumidor, contrato_versao, conteudo_json,"
        " caminho_saida) VALUES (?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            FERRAMENTA,
            consumidor,
            CONTRATO_VERSAO,
            json.dumps(conteudo, ensure_ascii=False, sort_keys=True),
            caminho.relative_to(pasta_dados).as_posix(),
        ),
    )
    conexao.commit()


def _carimbo(agora: datetime | None) -> str:
    return (agora or datetime.now(UTC)).strftime("%Y%m%d-%H%M%S")


def exportar_canonico(
    conexao: sqlite3.Connection, pasta_dados: Path, agora: datetime | None = None
) -> Resultado:
    """Grava ``dados/exportacoes/canonico_<data>.jsonl`` e registra em ``entrega``."""
    destino = pasta_dados / "exportacoes" / f"canonico_{_carimbo(agora)}.jsonl"
    if destino.exists():
        raise ExportacaoRecusada(f"exportação já existe: {destino}")
    destino.parent.mkdir(parents=True, exist_ok=True)
    contagens: Counter[str] = Counter()
    perdas: Counter[str] = Counter()
    resumo = hashlib.sha256()
    with destino.open("w", encoding="utf-8") as saida:
        for linha in linhas_canonicas(conexao, pasta_dados):
            texto = json.dumps(linha, ensure_ascii=False, sort_keys=True)
            saida.write(texto + "\n")
            resumo.update(texto.encode("utf-8"))
            contagens["enunciados"] += 1
            contagens["com_texto"] += int(linha["texto"] is not None)
            contagens["versoes"] += len(linha["versoes"])
            for perda in linha["perdas"]:
                perdas[perda["campo"]] += 1
    conteudo = {
        "contagens": dict(contagens),
        "perdas_por_campo": dict(perdas),
        "sha256_arquivo": "sha256:" + hashlib.sha256(destino.read_bytes()).hexdigest(),
    }
    _registrar_entrega(conexao, "canonico", conteudo, destino, pasta_dados)
    return Resultado(destino, conteudo)


def _yaml(valor: Any) -> str:
    """Valor como escalar YAML seguro (JSON é subconjunto do YAML 1.2)."""
    return json.dumps(valor, ensure_ascii=False)


def cabecalho_pandora(linha: dict[str, Any], versao: dict[str, Any]) -> dict[str, Any]:
    """Campos do cabeçalho do TXT do ``pandora_96`` (só os que têm valor)."""
    vigente = versao["versao_id"] == linha["versoes"][-1]["versao_id"]
    situacao = linha["situacao"]
    campos: dict[str, Any] = {
        "court_name": linha["court_name"],
        "legal_case_type": linha["pandora"]["legal_case_type"],
        "document_title": linha["document_title"],
        "precedent_hierarchy": linha["pandora"]["precedent_hierarchy"],
        "external_id": linha["external_id"],
        "external_source": EXTERNAL_SOURCE,
        "source_url": linha["origem"]["url"] if linha["origem"] else None,
    }
    if vigente:
        campos["precedent_status"] = situacao["convertida"]
        campos["precedent_status_source"] = situacao["literal"]
        campos["precedent_status_date"] = situacao["data"]
    if versao["texto_tipo"] == "TESE":
        campos["binding_thesis_text"] = versao["texto"]
    elif versao["texto_tipo"] == "EMENTA":
        campos["case_summary"] = versao["texto"]
    campos["source_metadata"] = {
        "contrato_versao": CONTRATO_VERSAO,
        "nivel_certificacao": linha["nivel_certificacao"],
        "versao_id": versao["versao_id"],
        "versao_vigente": vigente,
        "texto_tipo": versao["texto_tipo"],
        "sha256_texto": versao["sha256_texto"],
        "captura_id": versao["captura_id"],
        "perdas": linha["perdas"],
    }
    return {k: v for k, v in campos.items() if v is not None}


def exportar_pandora(
    conexao: sqlite3.Connection, pasta_dados: Path, agora: datetime | None = None
) -> Resultado:
    """Grava ``dados/exportacoes/pandora_96_<data>/raw/legal_case/*.txt`` (anexo A)."""
    raiz = pasta_dados / "exportacoes" / f"pandora_96_{_carimbo(agora)}"
    if raiz.exists():
        raise ExportacaoRecusada(f"exportação já existe: {raiz}")
    pasta = raiz / "raw" / "legal_case"
    pasta.mkdir(parents=True)
    contagens: Counter[str] = Counter()
    nao_exportados: Counter[str] = Counter()
    perdas: Counter[str] = Counter()
    for linha in linhas_canonicas(conexao, pasta_dados):
        if linha["pandora"]["legal_case_type"] is None:
            nao_exportados[f"{linha['court_name']}:{linha['especie']} sem legal_case_type"] += 1
            continue
        if not linha["versoes"]:
            nao_exportados["sem texto"] += 1
            continue
        for perda in linha["perdas"]:
            perdas[perda["campo"]] += 1
        for versao in linha["versoes"]:
            texto = (pasta_dados / versao["caminho_txt"]).read_bytes().decode("utf-8")
            dados = dict(versao, texto=texto)
            cabecalho = cabecalho_pandora(linha, dados)
            nome = linha["external_id"].replace(":", "_") + f"_v{versao['versao_id']}.txt"
            corpo = "---\n" + "".join(f"{k}: {_yaml(v)}\n" for k, v in cabecalho.items())
            corpo += "---\n" + texto + "\n"
            (pasta / nome).write_text(corpo, encoding="utf-8")
            contagens["arquivos"] += 1
        contagens["enunciados"] += 1
    conteudo = {
        "contagens": dict(contagens),
        "nao_exportados": dict(nao_exportados),
        "perdas_por_campo": dict(perdas),
    }
    (raiz / "manifesto.json").write_text(
        json.dumps(conteudo, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    _registrar_entrega(conexao, "pandora_96", conteudo, raiz, pasta_dados)
    return Resultado(raiz, conteudo)
