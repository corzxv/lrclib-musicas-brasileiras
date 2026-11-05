#!/usr/bin/env python3
"""Seleciona faixas do LRCLIB pelo idioma do TITULO e copia suas letras.

O texto da letra nunca e usado para decidir o idioma. Veja LEIA-ME.md.
"""
from __future__ import annotations

import argparse
from collections import OrderedDict
from contextlib import closing
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
import unicodedata
import urllib.request

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = Path(r"D:\TCC_LRCLIB\lrclib-db-dump-20261012T090639Z.sqlite3")
MODEL_URL = "https://dl.fbaipublicfiles.com/fasttext/supervised-models/lid.176.bin"
VERSION = 1


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def title_key(title):
    # Preserva acentos. Remove quebras de linha exigidas pelo fastText.
    return " ".join(unicodedata.normalize("NFC", title or "").casefold().split())


def read_only(path):
    if not path.is_file():
        raise ValueError(f"Banco nao encontrado: {path}")
    # immutable e apropriado somente para este dump estatico, nunca um banco ativo.
    wal = Path(str(path) + "-wal")
    if wal.exists() and wal.stat().st_size:
        raise ValueError("Ha um arquivo -wal ativo. Use uma copia estatica do dump.")
    conn = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA cache_size=-65536")  # Aproximadamente 64 MiB.
    return conn


def ensure_model(path):
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".download")
    print("Baixando modelo fastText (~126 MB), somente na primeira execucao...", flush=True)
    request = urllib.request.Request(MODEL_URL, headers={"User-Agent": "LRCLIB-title-filter/1"})
    with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as dest:
        total = 0
        while block := response.read(1024 * 1024):
            dest.write(block)
            total += len(block)
        expected = response.headers.get("Content-Length")
        if expected and total != int(expected):
            raise ValueError("Download incompleto. Execute novamente.")
    if total < 1_000_000:
        raise ValueError("O arquivo baixado nao parece ser o modelo esperado.")
    partial.replace(path)


class TitleDetector:
    def __init__(self, model, cache_size=100_000):
        self.model = model
        self.cache = OrderedDict()
        self.cache_size = cache_size

    def predict(self, keys):
        missing = list(dict.fromkeys(key[:512] for key in keys if key and key[:512] not in self.cache))
        predictions = {}
        if missing:
            labels, scores = self.model.predict(missing, k=1)
            predictions = {
                key: (label[0].removeprefix("__label__"), min(1.0, float(score[0])))
                for key, label, score in zip(missing, labels, scores)
            }
        result = []
        for key in keys:
            key = key[:512]
            if not key:
                result.append(("", 0.0))
            elif key in predictions:
                result.append(predictions[key])
            else:
                result.append(self.cache[key])
        # Atualiza somente depois de resolver o lote, para nao expulsar itens ainda usados.
        for key in keys:
            key = key[:512]
            if not key:
                continue
            if key in predictions:
                self.cache[key] = predictions[key]
            self.cache.move_to_end(key)
        while len(self.cache) > self.cache_size:
            self.cache.popitem(last=False)
        return result, len(missing)


def open_output(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS estado (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS candidatas (
            track_id INTEGER PRIMARY KEY,
            lyrics_id INTEGER,
            titulo TEXT,
            titulo_chave TEXT,
            artista TEXT,
            album TEXT,
            duracao REAL,
            idioma_titulo TEXT,
            score_titulo REAL,
            tem_letra INTEGER NOT NULL,
            instrumental INTEGER,
            letra TEXT,
            letra_sincronizada TEXT
        );
    """)
    return conn


def load_state(conn):
    row = conn.execute("SELECT valor FROM estado WHERE chave='execucao'").fetchone()
    return json.loads(row[0]) if row else None


def save_state(conn, state):
    conn.execute("INSERT OR REPLACE INTO estado VALUES ('execucao', ?)",
                 (json.dumps(state, ensure_ascii=False),))


def fetch_lyrics(source, candidates):
    ids = list(dict.fromkeys(row["last_lyrics_id"] for row in candidates if row["last_lyrics_id"] is not None))
    result = {}
    for offset in range(0, len(ids), 500):
        part = ids[offset:offset + 500]
        placeholders = ",".join("?" for _ in part)
        sql = f"SELECT id, plain_lyrics, synced_lyrics, instrumental FROM lyrics WHERE id IN ({placeholders})"
        result.update((row["id"], row) for row in source.execute(sql, part))
    return result


def atomic_json(path, data):
    partial = path.with_name(path.name + ".tmp")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    partial.replace(path)


def write_summary(output, folder, state):
    summary = dict(state)
    summary["metodo"] = "Idioma do titulo: fastText lid.176; letras nao classificadas."
    summary["aviso"] = "Candidatas: pode haver falsos positivos e musicas em portugues excluidas."
    summary["titulos_distintos_selecionados"] = output.execute(
        "SELECT count(DISTINCT titulo_chave) FROM candidatas").fetchone()[0]
    summary["artistas_distintos_selecionados"] = output.execute(
        "SELECT count(DISTINCT artista) FROM candidatas").fetchone()[0]
    atomic_json(folder / "resumo.json", summary)
    return summary


def export_csv(output, folder):
    dest = folder / "titulos_portugues.csv"
    partial = dest.with_name(dest.name + ".tmp")
    cursor = output.execute("""SELECT track_id, lyrics_id, titulo, artista, album, duracao,
                               score_titulo, tem_letra, instrumental
                               FROM candidatas ORDER BY track_id""")
    with partial.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow([column[0] for column in cursor.description])
        writer.writerows(cursor)
    partial.replace(dest)


def export_jsonl(output, folder):
    dest = folder / "letras_candidatas.jsonl.gz"
    partial = dest.with_name(dest.name + ".tmp")
    with gzip.open(partial, "wt", encoding="utf-8") as stream:
        for row in output.execute("SELECT * FROM candidatas WHERE tem_letra=1 ORDER BY track_id"):
            stream.write(json.dumps(dict(row), ensure_ascii=False) + "\n")
    partial.replace(dest)
    print(f"Letras exportadas: {dest}")


def run(args, source, output, folder):
    fingerprint = {
        "caminho": str(args.banco), "bytes": args.banco.stat().st_size,
        "mtime_ns": args.banco.stat().st_mtime_ns,
    }
    ensure_model(args.modelo)
    try:
        import fasttext
    except ImportError as exc:
        raise ValueError("Instale a dependencia: python -m pip install -r requirements.txt") from exc
    with args.modelo.open("rb") as stream:
        model_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    config = {"versao": VERSION, "min_score": args.min_score, "modelo_sha256": model_hash}
    state = load_state(output)
    if state and (state["origem"] != fingerprint or state["configuracao"] != config):
        raise ValueError("Banco, modelo ou min-score mudou. Escolha outra pasta com --saida.")
    if state and state["status"] == "concluido":
        print("A varredura desta pasta ja foi concluida.")
        return state
    if not state:
        state = {
            "origem": fingerprint, "configuracao": config,
            "iniciado_em": now(), "atualizado_em": now(), "status": "pausado",
            "ultimo_track_id": 0,
            "max_track_id": source.execute("SELECT coalesce(max(id),0) FROM tracks").fetchone()[0],
            "faixas_analisadas": 0, "titulos_selecionados": 0, "letras_extraidas": 0,
            "sem_letra_ou_instrumentais": 0, "inferencias_modelo": 0, "segundos_processamento": 0.0,
        }
        with output:
            save_state(output, state)
    detector = TitleDetector(fasttext.load_model(str(args.modelo)))
    invocation_rows = 0
    print(f"Origem: {args.banco}\nSaida: {folder}\nRetomando depois do track_id={state['ultimo_track_id']:,}", flush=True)
    # Keyset pagination: evita OFFSET crescente e nao le letras de faixas rejeitadas.
    while True:
        size = min(args.lote, args.limite - invocation_rows) if args.limite else args.lote
        if size <= 0:
            break
        tick = time.monotonic()
        rows = source.execute("""SELECT id, name, artist_name, album_name, duration, last_lyrics_id
                                 FROM tracks WHERE id > ? AND id <= ? ORDER BY id LIMIT ?""",
                              (state["ultimo_track_id"], state["max_track_id"], size)).fetchall()
        if not rows:
            break
        keys = [title_key(row["name"]) for row in rows]
        predictions, inferences = detector.predict(keys)
        selected = [(row, key, score) for row, key, (lang, score) in zip(rows, keys, predictions)
                    if lang == "pt" and score >= args.min_score]
        lyrics = fetch_lyrics(source, [item[0] for item in selected])
        inserts = []
        with_text = 0
        for row, key, score in selected:
            lyric = lyrics.get(row["last_lyrics_id"])
            plain = lyric["plain_lyrics"] if lyric else None
            synced = lyric["synced_lyrics"] if lyric else None
            instrumental = lyric["instrumental"] if lyric else None
            has_text = int(not instrumental and bool((plain or "").strip() or (synced or "").strip()))
            with_text += has_text
            inserts.append((row["id"], row["last_lyrics_id"], row["name"], key,
                            row["artist_name"], row["album_name"], row["duration"], "pt", score,
                            has_text, instrumental, plain, synced))
        updated = dict(state)
        updated.update({
            "ultimo_track_id": rows[-1]["id"], "atualizado_em": now(), "status": "pausado",
            "faixas_analisadas": state["faixas_analisadas"] + len(rows),
            "titulos_selecionados": state["titulos_selecionados"] + len(selected),
            "letras_extraidas": state["letras_extraidas"] + with_text,
            "sem_letra_ou_instrumentais": state["sem_letra_ou_instrumentais"] + len(selected) - with_text,
            "inferencias_modelo": state["inferencias_modelo"] + inferences,
            "segundos_processamento": state["segundos_processamento"] + time.monotonic() - tick,
        })
        # Resultado e cursor sao gravados na MESMA transacao: retomar nao duplica faixas.
        with output:
            output.executemany("INSERT INTO candidatas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", inserts)
            save_state(output, updated)
        state = updated
        invocation_rows += len(rows)
        rate = len(rows) / max(time.monotonic() - tick, 0.001)
        print(f"Analisadas: {state['faixas_analisadas']:,} | titulos PT: {state['titulos_selecionados']:,}"
              f" | com letra: {state['letras_extraidas']:,} | {rate:,.0f} faixas/s"
              f" | ID {state['ultimo_track_id']:,}/{state['max_track_id']:,}", flush=True)
    remaining = source.execute("SELECT 1 FROM tracks WHERE id > ? AND id <= ? LIMIT 1",
                               (state["ultimo_track_id"], state["max_track_id"])).fetchone()
    state["status"] = "pausado" if remaining else "concluido"
    state["atualizado_em"] = now()
    with output:
        save_state(output, state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", type=Path, default=DEFAULT_DB)
    parser.add_argument("--saida", type=Path, default=ROOT / "resultados_titulos")
    parser.add_argument("--modelo", type=Path, default=ROOT / "modelos" / "lid.176.bin")
    parser.add_argument("--lote", type=int, default=5000)
    parser.add_argument("--limite", type=int, default=0, help="Maximo de novas faixas nesta execucao; 0 = tudo.")
    parser.add_argument("--min-score", type=float, default=0.5, help="Score minimo do titulo; padrao 0.5.")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--resumo", action="store_true", help="Mostra as contagens salvas, sem varrer o dump.")
    actions.add_argument("--consultar", metavar="TEXTO", help="Busca titulo ou artista nos resultados salvos.")
    actions.add_argument("--exportar", action="store_true", help="Exporta CSV e letras em JSONL.gz; nao varre o dump.")
    args = parser.parse_args()
    if args.lote <= 0 or args.limite < 0 or not 0 <= args.min_score <= 1:
        parser.error("Use lote > 0, limite >= 0 e min-score entre 0 e 1.")
    args.banco = args.banco.resolve()
    args.modelo = args.modelo.resolve()
    folder = args.saida.resolve()
    db_path = folder / "resultados.sqlite3"
    if args.banco == db_path:
        parser.error("O banco de saida precisa ser diferente do dump original.")
    if args.resumo or args.consultar is not None or args.exportar:
        if not db_path.is_file():
            parser.error(f"Ainda nao existem resultados em {folder}")
        with closing(read_only_result(db_path)) as output:
            state = load_state(output)
            if not state:
                parser.error("Nao ha uma execucao salva nesta pasta.")
            if args.consultar is not None:
                pattern = "%" + args.consultar + "%"
                for row in output.execute("""SELECT track_id, titulo, artista, score_titulo, tem_letra
                                             FROM candidatas WHERE titulo LIKE ? OR artista LIKE ? LIMIT 30""",
                                          (pattern, pattern)):
                    print(json.dumps(dict(row), ensure_ascii=False))
            else:
                print(json.dumps(write_summary(output, folder, state), ensure_ascii=False, indent=2))
                if args.exportar:
                    export_csv(output, folder)
                    export_jsonl(output, folder)
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    with closing(read_only(args.banco)) as source, closing(open_output(db_path)) as output:
        try:
            state = run(args, source, output, folder)
        except KeyboardInterrupt:
            print("\nInterrompido. O ultimo lote confirmado esta salvo; repita o comando para retomar.")
            state = load_state(output)
        if state:
            print("Gerando resumo e CSV de titulos...", flush=True)
            write_summary(output, folder, state)
            export_csv(output, folder)
            print(f"Status: {state['status']} | {state['titulos_selecionados']:,} faixas selecionadas"
                  f" | {state['letras_extraidas']:,} com letra.\nConsulte: {folder}")
    return 0


def read_only_result(path):
    # Resultados usam WAL e podem estar sendo gravados: nao usar immutable aqui.
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)
