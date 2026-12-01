"""Registro append-only de enunciados, versões de texto e eventos.

Regras: enunciado novo → ``enunciado`` + ``versao_enunciado`` + evento ``COLETA``;
mesmo texto → nada; texto diferente → nova versão + ``NOVA_VERSAO_TEXTO``;
situação literal diferente da última → ``MUDANCA_SITUACAO``. O TXT gravado é o
texto exatamente como veio da fonte.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.padronizacao import impressao, padronizar
from claw_precedentes.vocabulario import converter_situacao, familia_do_tribunal, ler_json

FERRAMENTA = "registro"


@dataclass(frozen=True)
class Enunciado:
    external_id: str
    court_name: str
    especie: str
    orgao: str | None
    numero: str | None
    fonte_id: str


@dataclass
class ResultadoRegistro:
    novo_enunciado: bool = False
    nova_versao: bool = False
    mudanca_situacao: bool = False
    eventos: list[str] = field(default_factory=list)


def _json(dados: dict[str, Any]) -> str:
    return json.dumps(dados, ensure_ascii=False, sort_keys=True)


def gravar_evento(
    conexao: sqlite3.Connection,
    tipo_evento: str,
    dados: dict[str, Any],
    execucao_id: str | None,
    external_id: str | None = None,
    fonte_id: str | None = None,
    captura_id: int | None = None,
) -> None:
    conexao.execute(
        "INSERT INTO evento (criado_em, ferramenta, external_id, fonte_id, tipo_evento,"
        " dados_json, captura_id, execucao_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            FERRAMENTA,
            external_id,
            fonte_id,
            tipo_evento,
            _json(dados),
            captura_id,
            execucao_id,
        ),
    )


def registrar_rejeicao(
    conexao: sqlite3.Connection,
    tipo_evento: str,
    dados: dict[str, Any],
    execucao_id: str | None,
    *,
    fonte_id: str,
    posicao: int,
    impressao_item: str,
    captura_id: int | None = None,
) -> bool:
    """Grava QUEBRA_COLETA/DUPLICIDADE só se não há evento igual; devolve se gravou.

    Igual = mesmo tipo, mesma fonte, mesma posição (``dados_json.linha``) e mesmo
    conteúdo do item (``dados_json.sha256_linha``).
    """
    achado = conexao.execute(
        "SELECT 1 FROM evento WHERE tipo_evento = ? AND fonte_id = ?"
        " AND json_extract(dados_json, '$.linha') = ?"
        " AND json_extract(dados_json, '$.sha256_linha') = ? LIMIT 1",
        (tipo_evento, fonte_id, posicao, impressao_item),
    ).fetchone()
    if achado is not None:
        return False
    gravar_evento(
        conexao,
        tipo_evento,
        {"linha": posicao, "sha256_linha": impressao_item, **dados},
        execucao_id,
        fonte_id=fonte_id,
        captura_id=captura_id,
    )
    return True


def registrar_saltos(
    conexao: sqlite3.Connection,
    court_name: str,
    especie: str,
    numeros: set[int],
    explicacao_base: str,
    data: str,
    ferramenta: str,
    orgao: str | None = None,
) -> list[int]:
    """Grava os números ausentes entre 1 e o maior lido, sem repetir a mesma explicação-base.

    A explicação gravada é ``<explicacao_base> em <data>``. ``orgao`` separa a numeração
    das espécies que numeram por órgão (OJ do TST).
    """
    if not numeros:
        return []
    novos: list[int] = []
    for numero in range(1, max(numeros) + 1):
        if numero in numeros:
            continue
        existente = conexao.execute(
            "SELECT 1 FROM salto_numeracao WHERE court_name = ? AND especie = ?"
            " AND orgao IS ? AND numero = ? AND explicacao LIKE ? LIMIT 1",
            (court_name, especie, orgao, str(numero), explicacao_base + " em %"),
        ).fetchone()
        if existente is not None:
            continue
        conexao.execute(
            "INSERT INTO salto_numeracao (criado_em, ferramenta, court_name, especie, orgao,"
            " numero, explicacao) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                agora_utc(),
                ferramenta,
                court_name,
                especie,
                orgao,
                str(numero),
                f"{explicacao_base} em {data}",
            ),
        )
        novos.append(numero)
    return novos


def _ultima_situacao(conexao: sqlite3.Connection, external_id: str) -> str | None:
    linha = conexao.execute(
        "SELECT dados_json FROM evento WHERE external_id = ?"
        " AND tipo_evento IN ('COLETA', 'MUDANCA_SITUACAO')"
        " ORDER BY criado_em DESC, id DESC LIMIT 1",
        (external_id,),
    ).fetchone()
    if linha is None:
        return None
    dados = json.loads(linha[0])
    valor = dados.get("situacao", dados.get("situacao_nova"))
    return None if valor is None else str(valor)


def _converter(court_name: str, situacao: str | None) -> str | None:
    if situacao is None:
        return None
    try:
        return converter_situacao(familia_do_tribunal(court_name), situacao)
    except ValueError:
        return None


def reconverter_situacoes(
    conexao: sqlite3.Connection, court_name: str, execucao_id: str
) -> list[str]:
    """Grava ``MUDANCA_SITUACAO`` onde a tabela de conversão atual muda a situação convertida.

    O literal é o mesmo do último evento de situação; muda só ``situacao_convertida``.
    Nada é apagado nem alterado. Devolve os identificadores com evento novo.
    """
    versao = str(ler_json("conversao_situacao")["versao"])
    alterados: list[str] = []
    for (external_id,) in conexao.execute(
        "SELECT external_id FROM enunciado WHERE court_name = ? ORDER BY id", (court_name,)
    ).fetchall():
        linha = conexao.execute(
            "SELECT dados_json, fonte_id, captura_id FROM evento WHERE external_id = ?"
            " AND tipo_evento IN ('COLETA', 'MUDANCA_SITUACAO')"
            " ORDER BY criado_em DESC, id DESC LIMIT 1",
            (external_id,),
        ).fetchone()
        if linha is None:
            continue
        dados = json.loads(linha[0])
        literal = dados.get("situacao", dados.get("situacao_nova"))
        if literal is None:
            continue
        anterior = dados.get("situacao_convertida")
        atual = _converter(court_name, str(literal))
        if atual == anterior:
            continue
        gravar_evento(
            conexao,
            "MUDANCA_SITUACAO",
            {
                "situacao_anterior": literal,
                "situacao_nova": literal,
                "situacao_convertida_anterior": anterior,
                "situacao_convertida": atual,
                "motivo": f"reconversão pela tabela conversao_situacao {versao}",
            },
            execucao_id,
            external_id,
            linha[1],
            linha[2],
        )
        alterados.append(external_id)
    return alterados


def _gravar_txt(pasta_dados: Path, enunciado: Enunciado, sha: str, texto: str) -> str:
    numero = enunciado.numero or "sem_numero"
    partes = [enunciado.court_name, enunciado.especie]
    if enunciado.orgao:
        partes.append(enunciado.orgao)
    relativo = "/".join(["textos", *partes, numero, sha.removeprefix("sha256:")[:12] + ".txt"])
    destino = pasta_dados / relativo
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(texto.encode("utf-8"))
    return relativo


def registrar_sem_texto(
    conexao: sqlite3.Connection,
    enunciado: Enunciado,
    captura_id: int,
    execucao_id: str,
    situacao: str | None = None,
) -> ResultadoRegistro:
    """Enunciado que a fonte mostra sem texto: ``COLETA`` com ``sem_texto``, sem versão."""
    _anotar_presenca(execucao_id, enunciado.external_id)
    resultado = ResultadoRegistro()
    ext = enunciado.external_id
    if mais_recente(conexao, "enunciado", "external_id", ext) is None:
        conexao.execute(
            "INSERT INTO enunciado (criado_em, ferramenta, external_id, court_name, especie,"
            " orgao, numero) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                agora_utc(),
                FERRAMENTA,
                ext,
                enunciado.court_name,
                enunciado.especie,
                enunciado.orgao,
                enunciado.numero,
            ),
        )
        gravar_evento(
            conexao,
            "COLETA",
            {
                "situacao": situacao,
                "situacao_convertida": _converter(enunciado.court_name, situacao),
                "sem_texto": True,
            },
            execucao_id,
            ext,
            enunciado.fonte_id,
            captura_id,
        )
        resultado.novo_enunciado = True
        resultado.eventos.append("COLETA")
        return resultado
    anterior = _ultima_situacao(conexao, ext)
    if situacao != anterior:
        gravar_evento(
            conexao,
            "MUDANCA_SITUACAO",
            {
                "situacao_anterior": anterior,
                "situacao_nova": situacao,
                "situacao_convertida": _converter(enunciado.court_name, situacao),
            },
            execucao_id,
            ext,
            enunciado.fonte_id,
            captura_id,
        )
        resultado.mudanca_situacao = True
        resultado.eventos.append("MUDANCA_SITUACAO")
    return resultado


def registrar_versao(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    enunciado: Enunciado,
    texto: str,
    texto_tipo: str,
    campos: dict[str, Any],
    captura_id: int,
    execucao_id: str,
    situacao: str | None = None,
) -> ResultadoRegistro:
    """Registra o texto e a situação de um enunciado, sem nunca sobrescrever."""
    _anotar_presenca(execucao_id, enunciado.external_id)
    resultado = ResultadoRegistro()
    sha = impressao(padronizar(texto))
    ext = enunciado.external_id
    existente = mais_recente(conexao, "enunciado", "external_id", ext)
    versao = mais_recente(conexao, "versao_enunciado", "external_id", ext)

    if existente is None:
        conexao.execute(
            "INSERT INTO enunciado (criado_em, ferramenta, external_id, court_name, especie,"
            " orgao, numero) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                agora_utc(),
                FERRAMENTA,
                ext,
                enunciado.court_name,
                enunciado.especie,
                enunciado.orgao,
                enunciado.numero,
            ),
        )
        resultado.novo_enunciado = True

    if versao is None or versao["sha256_texto"] != sha:
        caminho = _gravar_txt(pasta_dados, enunciado, sha, texto)
        conexao.execute(
            "INSERT INTO versao_enunciado (criado_em, ferramenta, external_id, captura_id,"
            " sha256_texto, texto_tipo, caminho_txt, campos_fonte_json)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (agora_utc(), FERRAMENTA, ext, captura_id, sha, texto_tipo, caminho, _json(campos)),
        )
        resultado.nova_versao = True

    if resultado.novo_enunciado:
        gravar_evento(
            conexao,
            "COLETA",
            {
                "situacao": situacao,
                "situacao_convertida": _converter(enunciado.court_name, situacao),
                "sha256_texto": sha,
                "texto_tipo": texto_tipo,
            },
            execucao_id,
            ext,
            enunciado.fonte_id,
            captura_id,
        )
        resultado.eventos.append("COLETA")
        return resultado

    if resultado.nova_versao:
        gravar_evento(
            conexao,
            "NOVA_VERSAO_TEXTO",
            {
                "sha256_anterior": None if versao is None else versao["sha256_texto"],
                "sha256_novo": sha,
                "texto_tipo": texto_tipo,
            },
            execucao_id,
            ext,
            enunciado.fonte_id,
            captura_id,
        )
        resultado.eventos.append("NOVA_VERSAO_TEXTO")

    anterior = _ultima_situacao(conexao, ext)
    if situacao != anterior:
        gravar_evento(
            conexao,
            "MUDANCA_SITUACAO",
            {
                "situacao_anterior": anterior,
                "situacao_nova": situacao,
                "situacao_convertida": _converter(enunciado.court_name, situacao),
            },
            execucao_id,
            ext,
            enunciado.fonte_id,
            captura_id,
        )
        resultado.mudanca_situacao = True
        resultado.eventos.append("MUDANCA_SITUACAO")
    return resultado


MOTIVO_ERRO_EXTRACAO = "erro de extração corrigido"


def marcar_erro_de_extracao(
    conexao: sqlite3.Connection, versao_errada: int, versao_correta: int, execucao_id: str
) -> bool:
    """Grava REVISAO_HUMANA para a versão errada (uma vez só); devolve se gravou.

    As duas versões precisam ser do mesmo enunciado, e a correta precisa ser posterior.
    A exportação ignora versões marcadas assim (``versao_id_errada`` no evento).
    """
    linhas = {
        int(i): str(e)
        for i, e in conexao.execute(
            "SELECT id, external_id FROM versao_enunciado WHERE id IN (?, ?)",
            (versao_errada, versao_correta),
        )
    }
    if len(linhas) != 2 or linhas[versao_errada] != linhas[versao_correta]:
        raise ValueError("as duas versões precisam existir e ser do mesmo enunciado")
    if versao_correta <= versao_errada:
        raise ValueError("a versão correta precisa ser posterior à errada")
    ja = conexao.execute(
        "SELECT 1 FROM evento WHERE tipo_evento = 'REVISAO_HUMANA'"
        " AND json_extract(dados_json, '$.versao_id_errada') = ? LIMIT 1",
        (versao_errada,),
    ).fetchone()
    if ja is not None:
        return False
    gravar_evento(
        conexao,
        "REVISAO_HUMANA",
        {
            "motivo": MOTIVO_ERRO_EXTRACAO,
            "versao_id_errada": versao_errada,
            "versao_id_correta": versao_correta,
        },
        execucao_id,
        external_id=linhas[versao_errada],
    )
    return True


# --- Memória dos sites (brief 027) ------------------------------------------------------

LIMITE_QUEDA = 0.10
_MEMORIA: dict[str, dict[str, Any]] = {}


class ColetaSuspensa(RuntimeError):
    """A estrutura da fonte mudou e os itens caíram mais que o limite: nada é gravado."""


def _anotar_presenca(execucao_id: str, external_id: str) -> None:
    _MEMORIA.setdefault(execucao_id, {}).setdefault("presentes", set()).add(external_id)


def impressao_estrutura(estrutura: Iterable[str]) -> str:
    """Impressão digital da estrutura lida (conjunto de rótulos e campos, sem texto)."""
    corpo = "\n".join(sorted(set(estrutura)))
    return "sha256:" + hashlib.sha256(corpo.encode("utf-8")).hexdigest()


def _ultima_memoria(conexao: sqlite3.Connection, fonte_id: str) -> dict[str, Any] | None:
    linha = conexao.execute(
        "SELECT contagens_json FROM execucao_evento WHERE fonte_id = ? AND fase = 'CONCLUIDA'"
        " AND json_extract(contagens_json, '$.memoria') IS NOT NULL ORDER BY id DESC LIMIT 1",
        (fonte_id,),
    ).fetchone()
    if linha is None:
        return None
    memoria: dict[str, Any] = json.loads(linha[0])["memoria"]
    return memoria


def _ja_existe(
    conexao: sqlite3.Connection, tipo: str, fonte_id: str, chave: str, valor: str
) -> bool:
    return (
        conexao.execute(
            "SELECT 1 FROM evento WHERE tipo_evento = ? AND fonte_id = ?"
            f" AND json_extract(dados_json, '$.{chave}') = ? LIMIT 1",
            (tipo, fonte_id, valor),
        ).fetchone()
        is not None
    )


def conferir_estrutura(
    conexao: sqlite3.Connection,
    fonte_id: str,
    execucao_id: str,
    estrutura: Iterable[str],
    itens: int,
    captura_id: int | None = None,
    cancelados_avisados: int = 0,
    parte: str = "",
) -> None:
    """Compara a estrutura e o total de itens com a última coleta concluída, antes de gravar.

    ``parte`` separa as listas de uma mesma fonte (por exemplo uma por tipo de tema).
    Estrutura diferente grava ``MUDANCA_PAGINA`` (uma vez por estrutura nova). Se, além disso,
    os itens caírem mais de ``LIMITE_QUEDA`` (descontados os cancelamentos avisados pela
    fonte), grava ``QUEBRA_COLETA`` com ``suspensao`` e levanta ``ColetaSuspensa``.
    """
    rotulos = sorted(set(estrutura))
    nova = impressao_estrutura(rotulos)
    partes = _MEMORIA.setdefault(execucao_id, {}).setdefault("partes", {})
    partes[parte] = {"estrutura": nova, "itens": itens}
    memoria = _ultima_memoria(conexao, fonte_id)
    anterior = ((memoria or {}).get("partes") or {}).get(parte)
    if anterior is None or not anterior.get("estrutura") or anterior["estrutura"] == nova:
        return
    if not _ja_existe(conexao, "MUDANCA_PAGINA", fonte_id, "estrutura_nova", nova):
        gravar_evento(
            conexao,
            "MUDANCA_PAGINA",
            {
                "parte": parte,
                "estrutura_anterior": anterior["estrutura"],
                "estrutura_nova": nova,
                "rotulos_novos": rotulos,
                "itens_anteriores": anterior.get("itens"),
                "itens": itens,
            },
            execucao_id,
            fonte_id=fonte_id,
            captura_id=captura_id,
        )
    itens_anteriores = int(anterior.get("itens") or 0)
    queda = itens_anteriores - itens - cancelados_avisados
    if itens_anteriores and queda > LIMITE_QUEDA * itens_anteriores:
        motivo = (
            f"estrutura mudou e os itens caíram de {itens_anteriores} para {itens}: coleta suspensa"
        )
        if not _ja_existe(conexao, "QUEBRA_COLETA", fonte_id, "estrutura_suspensa", nova):
            gravar_evento(
                conexao,
                "QUEBRA_COLETA",
                {"motivo": motivo, "suspensao": True, "parte": parte, "estrutura_suspensa": nova},
                execucao_id,
                fonte_id=fonte_id,
                captura_id=captura_id,
            )
        conexao.commit()
        raise ColetaSuspensa(motivo)
    conexao.commit()


def _estado_presenca(conexao: sqlite3.Connection, fonte_id: str) -> dict[str, str]:
    estado: dict[str, str] = {}
    for external_id, tipo in conexao.execute(
        "SELECT external_id, tipo_evento FROM evento WHERE fonte_id = ?"
        " AND tipo_evento IN ('DESAPARECIMENTO', 'REAPARECIMENTO') ORDER BY id",
        (fonte_id,),
    ):
        estado[str(external_id)] = str(tipo)
    return estado


def fechar_memoria(
    conexao: sqlite3.Connection, execucao_id: str, fonte_id: str | None
) -> dict[str, Any] | None:
    """Grava ``DESAPARECIMENTO`` e ``REAPARECIMENTO`` da execução concluída; devolve a memória.

    Compara os enunciados registrados nesta execução com os da última coleta concluída da
    mesma fonte. Sem enunciado registrado (fonte só de conferência), não avalia presença.
    """
    memoria = _MEMORIA.pop(execucao_id, {})
    presentes: set[str] = memoria.get("presentes", set())
    resultado: dict[str, Any] = {
        "partes": memoria.get("partes", {}),
        "presentes": sorted(presentes) or None,
        "desaparecimentos": 0,
        "reaparecimentos": 0,
    }
    if fonte_id is None or not presentes:
        return resultado
    anterior = _ultima_memoria(conexao, fonte_id)
    estado = _estado_presenca(conexao, fonte_id)
    capturas = [
        int(i)
        for (i,) in conexao.execute(
            "SELECT id FROM captura WHERE execucao_id = ? ORDER BY id", (execucao_id,)
        )
    ]
    for external_id in sorted(presentes):
        if estado.get(external_id) == "DESAPARECIMENTO":
            gravar_evento(
                conexao,
                "REAPARECIMENTO",
                {"capturas_atuais": capturas},
                execucao_id,
                external_id=external_id,
                fonte_id=fonte_id,
            )
            resultado["reaparecimentos"] += 1
    anteriores = set((anterior or {}).get("presentes") or [])
    for external_id in sorted(anteriores - presentes):
        if estado.get(external_id) == "DESAPARECIMENTO":
            continue
        ultima = conexao.execute(
            "SELECT max(captura_id) FROM evento WHERE external_id = ? AND fonte_id = ?"
            " AND captura_id IS NOT NULL",
            (external_id, fonte_id),
        ).fetchone()[0]
        gravar_evento(
            conexao,
            "DESAPARECIMENTO",
            {"captura_anterior": ultima, "capturas_atuais": capturas},
            execucao_id,
            external_id=external_id,
            fonte_id=fonte_id,
        )
        resultado["desaparecimentos"] += 1
    return resultado


def descartar_memoria(execucao_id: str) -> None:
    """Esquece a memória de uma execução que falhou (coleta com erro não conta)."""
    _MEMORIA.pop(execucao_id, None)
