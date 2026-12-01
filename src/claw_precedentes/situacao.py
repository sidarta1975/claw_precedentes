"""Comando de situação (brief 028): o que o banco tem, por tribunal e espécie, e por fonte.

Só lê o banco. Mostra totais, saltos, última coleta de cada fonte e o resultado, quebras
pendentes (coletas suspensas pelo brief 027 e itens rejeitados) e o nível de certificação
(``vocabularios/certificacao.json``).
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from claw_precedentes.vocabulario import ler_json


def abrir_leitura(banco: Path) -> sqlite3.Connection:
    """Conexão só de leitura (``mode=ro``)."""
    conexao = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
    conexao.row_factory = sqlite3.Row
    return conexao


def _por_tribunal(conexao: sqlite3.Connection, nivel: str) -> list[dict[str, Any]]:
    grupos: dict[tuple[str, str], dict[str, Any]] = {}
    for linha in conexao.execute(
        "SELECT e.court_name, e.especie, COUNT(DISTINCT e.external_id) AS enunciados,"
        " COUNT(DISTINCT v.external_id) AS com_texto"
        " FROM enunciado e LEFT JOIN versao_enunciado v ON v.external_id = e.external_id"
        " GROUP BY e.court_name, e.especie ORDER BY e.court_name, e.especie"
    ):
        grupos[(linha["court_name"], linha["especie"])] = {
            "tribunal": linha["court_name"],
            "especie": linha["especie"],
            "enunciados": int(linha["enunciados"]),
            "sem_texto": int(linha["enunciados"]) - int(linha["com_texto"]),
            "saltos": 0,
            "fontes": [],
            "nivel": nivel,
        }
    for linha in conexao.execute(
        "SELECT court_name, especie, COUNT(*) AS n FROM salto_numeracao GROUP BY 1, 2"
    ):
        grupo = grupos.get((linha["court_name"], linha["especie"]))
        if grupo is not None:
            grupo["saltos"] = int(linha["n"])
    fontes: dict[tuple[str, str], set[str]] = defaultdict(set)
    for linha in conexao.execute(
        "SELECT DISTINCT e.court_name, e.especie, ev.fonte_id FROM evento ev"
        " JOIN enunciado e ON e.external_id = ev.external_id"
        " WHERE ev.tipo_evento = 'COLETA' AND ev.fonte_id IS NOT NULL"
    ):
        fontes[(linha["court_name"], linha["especie"])].add(str(linha["fonte_id"]))
    for chave, nomes in fontes.items():
        if chave in grupos:
            grupos[chave]["fontes"] = sorted(nomes)
    return list(grupos.values())


def _por_fonte(conexao: sqlite3.Connection) -> list[dict[str, Any]]:
    saida: list[dict[str, Any]] = []
    for (fonte_id,) in conexao.execute(
        "SELECT DISTINCT fonte_id FROM execucao_evento WHERE modulo = 'coleta'"
        " AND fonte_id IS NOT NULL ORDER BY fonte_id"
    ):
        ultima = conexao.execute(
            "SELECT execucao_id, fase, criado_em, erro FROM execucao_evento"
            " WHERE fonte_id = ? AND fase IN ('CONCLUIDA', 'ERRO') ORDER BY id DESC LIMIT 1",
            (fonte_id,),
        ).fetchone()
        concluida = conexao.execute(
            "SELECT criado_em FROM execucao_evento WHERE fonte_id = ? AND fase = 'CONCLUIDA'"
            " ORDER BY id DESC LIMIT 1",
            (fonte_id,),
        ).fetchone()
        suspensoes = [
            {"criado_em": c, "motivo": json.loads(d).get("motivo")}
            for c, d in conexao.execute(
                "SELECT criado_em, dados_json FROM evento WHERE fonte_id = ?"
                " AND tipo_evento = 'QUEBRA_COLETA'"
                " AND json_extract(dados_json, '$.suspensao') = 1"
                " AND criado_em > ? ORDER BY id",
                (fonte_id, concluida["criado_em"] if concluida else ""),
            )
        ]
        rejeitados = conexao.execute(
            "SELECT COUNT(*) FROM evento WHERE fonte_id = ?"
            " AND tipo_evento IN ('QUEBRA_COLETA', 'DUPLICIDADE')"
            " AND json_extract(dados_json, '$.suspensao') IS NULL",
            (fonte_id,),
        ).fetchone()[0]
        saida.append(
            {
                "fonte_id": fonte_id,
                "ultima_coleta": ultima["criado_em"] if ultima else None,
                "resultado": ultima["fase"] if ultima else None,
                "erro": ultima["erro"] if ultima else None,
                "ultima_concluida": concluida["criado_em"] if concluida else None,
                "suspensoes_pendentes": suspensoes,
                "itens_rejeitados": int(rejeitados),
            }
        )
    return saida


def situacao(conexao: sqlite3.Connection) -> dict[str, Any]:
    """Situação completa: por tribunal e espécie, por fonte e fontes sem coleta automática."""
    certificacao = ler_json("certificacao")
    fontes = _por_fonte(conexao)
    return {
        "por_tribunal": _por_tribunal(conexao, str(certificacao["padrao_coletado"])),
        "por_fonte": fontes,
        "sem_coleta": certificacao["sem_coleta"],
        "bloqueadas_na_ultima_coleta": [
            f["fonte_id"]
            for f in fontes
            if f["resultado"] == "ERRO" and "fonte pulada" in (f["erro"] or "")
        ],
        "quebras_pendentes": [f["fonte_id"] for f in fontes if f["suspensoes_pendentes"]],
    }


def resumo(dados: dict[str, Any]) -> list[str]:
    """Texto curto da situação, uma linha por grupo."""
    linhas = ["TRIBUNAL ESPECIE: enunciados (sem texto) saltos nivel"]
    for g in dados["por_tribunal"]:
        linhas.append(
            f"{g['tribunal']} {g['especie']}: {g['enunciados']} ({g['sem_texto']})"
            f" saltos {g['saltos']} {g['nivel']}"
        )
    erros = [f for f in dados["por_fonte"] if f["resultado"] == "ERRO"]
    linhas.append(f"fontes: {len(dados['por_fonte'])}; última coleta com erro: {len(erros)}")
    for f in erros:
        linhas.append(f"  ERRO {f['fonte_id']} em {f['ultima_coleta']}: {(f['erro'] or '')[:120]}")
    for f in dados["por_fonte"]:
        for s in f["suspensoes_pendentes"]:
            linhas.append(f"  SUSPENSA {f['fonte_id']}: {s['motivo']}")
    linhas.append("sem coleta automática:")
    for s in dados["sem_coleta"]:
        linhas.append(
            f"  {s['tribunal']} {s['tipo']}: {s['nivel']} ({s['verificado_em']}, {s['motivo']})"
        )
    return linhas
