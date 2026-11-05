"""Varre o LRCLIB inteiro: idioma da letra, referencia BR e musicas agrupadas.

Nao filtra pelo titulo. Usa o mesmo criterio de idioma do diagnostico.
"""
from collections import Counter, OrderedDict, deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import signal
import sqlite3
import sys
import time
import unicodedata

from diagnosticar_selecao import base_title, classify, clean_words
from extrair_por_titulo import DEFAULT_DB, ROOT, atomic_json, ensure_model, now, read_only

VERSION = 2
_MODEL = None
_CACHE = None


def init_worker(model_path, ignore_interrupt=False):
    global _MODEL, _CACHE
    import fasttext
    if ignore_interrupt:
        signal.signal(signal.SIGINT,signal.SIG_IGN)
    _MODEL = fasttext.load_model(model_path)
    _CACHE = OrderedDict()


def process_batch(rows):
    """Retorna apenas classificacoes; o processo principal grava o SQLite."""
    keys = []
    missing = {}
    result = []
    for row in rows:
        if row["instrumental"]:
            keys.append(None)
            result.append({"decisao": "instrumental"})
        elif not row["texto"] or not row["texto"].strip():
            keys.append(None)
            result.append({"decisao": "sem_letra"})
        else:
            key = hashlib.sha256(row["texto"].encode("utf-8")).digest()
            keys.append(key)
            result.append(None)
            if key not in _CACHE and key not in missing:
                missing[key] = row["texto"]
    new = {}
    if missing:
        # A funcao do diagnostico tambem retorna metadados; aqui usamos so os scores.
        records = [{"track_id": 0, "titulo": "", "artista": "", "album": "", "score_titulo": None,
                    "letra": text, "letra_sincronizada": None} for text in missing.values()]
        predictions = classify(_MODEL, records)
        fields = ("palavras_letra", "idioma_letra", "score_letra", "score_pt_top3",
                  "idiomas_trechos", "scores_trechos", "decisao")
        new = {key: {field: prediction[field] for field in fields}
               for key, prediction in zip(missing, predictions)}
    for index, key in enumerate(keys):
        if key is not None:
            result[index] = new[key] if key in new else _CACHE[key]
    for key in keys:
        if key is not None:
            if key in new:
                _CACHE[key] = new[key]
            _CACHE.move_to_end(key)
    while len(_CACHE) > 30000:
        _CACHE.popitem(last=False)
    return result, len(missing)


def artist_key(value):
    value = unicodedata.normalize("NFKD", value or "").casefold().replace("&", " e ")
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^\w\s]", " ", value).split())


class ArtistIndex:
    def __init__(self, catalog):
        self.entities = {item["id"]: item for item in catalog["artistas"]}
        self.names = {}
        self.aliases = {}
        for item in catalog["artistas"]:
            key = artist_key(item["nome"])
            if len(key) >= 4:
                self.names.setdefault(key, set()).add(item["id"])
            for alias in item["aliases"]:
                key = artist_key(alias)
                # Aliases muito curtos/comuns aumentam o risco de homonimos.
                if len(key) >= 7 and len(key.split()) >= 2:
                    self.aliases.setdefault(key, set()).add(item["id"])

    def lookup(self, name):
        key = artist_key(name)
        matches = self.names.get(key) or self.aliases.get(key) or set()
        if len(matches) == 1:
            return "br_referencia", next(iter(matches)), "nome_completo"
        if len(matches) > 1:
            return "ambiguo", None, "homonimo"
        # Primeiro tenta o credito completo, para preservar duplas e nomes de bandas.
        principal = re.split(r"\s*(?:;|,|\bfeat\.?\s|\bft\.?\s|\bfeaturing\s|\bwith\s)\s*",
                             name or "", maxsplit=1, flags=re.I)[0]
        first = re.split(r"\s*(?:&|\s+e\s+)\s*",principal,maxsplit=1,flags=re.I)[0]
        # Retira primeiro o convidado: "Jorge & Mateus feat. X" continua uma dupla.
        for principal in dict.fromkeys((principal,first)):
            if principal == name:
                continue
            key = artist_key(principal)
            matches = self.names.get(key) or self.aliases.get(key) or set()
            if len(matches) == 1:
                return "br_referencia", next(iter(matches)), "artista_principal"
            if len(matches) > 1:
                return "ambiguo", None, "homonimo_principal"
        return "nao_resolvido", None, "sem_correspondencia"


def open_output(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS estado (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS artistas_referencia (
            id TEXT PRIMARY KEY, nome TEXT, spotify_ids TEXT, mbids TEXT, fontes TEXT);
        CREATE TABLE IF NOT EXISTS portugues (
            track_id INTEGER PRIMARY KEY, lyrics_id INTEGER, titulo TEXT, artista TEXT,
            album TEXT, duracao REAL, palavras INTEGER, score_letra REAL,
            score_pt REAL, idiomas_trechos TEXT, scores_trechos TEXT, letra TEXT,
            origem_status TEXT, artista_ref TEXT, correspondencia TEXT,
            titulo_base TEXT, grupo_id TEXT, versao_identificada INTEGER,
            texto_sha256 TEXT);
        CREATE INDEX IF NOT EXISTS idx_portugues_grupo ON portugues(origem_status,grupo_id);
        CREATE TABLE IF NOT EXISTS revisao_idioma (
            track_id INTEGER PRIMARY KEY, lyrics_id INTEGER, titulo TEXT, artista TEXT,
            album TEXT, palavras INTEGER, idioma TEXT, score REAL, score_pt REAL,
            idiomas_trechos TEXT, scores_trechos TEXT, origem_status TEXT, artista_ref TEXT);
        CREATE TABLE IF NOT EXISTS musicas (
            grupo_id TEXT PRIMARY KEY, track_id_representante INTEGER,
            quantidade_versoes INTEGER, conflito_letra INTEGER);
        CREATE VIEW IF NOT EXISTS base_brasileira AS
            SELECT m.grupo_id AS musica_id,p.track_id,p.lyrics_id,p.titulo,p.titulo_base,
                   p.artista,a.nome AS artista_canonico,p.album,p.duracao,
                   p.score_letra,p.palavras,p.letra,p.artista_ref,p.correspondencia,
                   a.spotify_ids,a.mbids,a.fontes,m.quantidade_versoes
            FROM musicas m JOIN portugues p ON p.track_id=m.track_id_representante
            JOIN artistas_referencia a ON a.id=p.artista_ref
            WHERE m.conflito_letra=0;
    """)
    return conn


def load_state(conn):
    row = conn.execute("SELECT valor FROM estado WHERE chave='execucao'").fetchone()
    return json.loads(row[0]) if row else None


def save_state(conn, state):
    conn.execute("INSERT OR REPLACE INTO estado VALUES ('execucao',?)", (json.dumps(state, ensure_ascii=False),))


def plain_text(text, text_type):
    if text_type == "plain":
        return text
    # Converte a alternativa LRC em texto, preservando caixa, versos e pontuacao.
    text = re.sub(r"\[[^\]\n]*\]", "", text)
    text = re.sub(r"<\d{1,3}:\d{2}(?:[.:]\d+)?>", "", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


SQL_BATCH = """
    SELECT t.id AS track_id,t.last_lyrics_id AS lyrics_id,t.name AS titulo,
           t.artist_name AS artista,t.album_name AS album,t.duration AS duracao,l.instrumental,
           CASE WHEN l.instrumental THEN NULL
                WHEN length(trim(l.plain_lyrics,char(9)||char(10)||char(13)||' '))>0
                THEN l.plain_lyrics ELSE l.synced_lyrics END AS texto,
           CASE WHEN length(trim(l.plain_lyrics,char(9)||char(10)||char(13)||' '))>0
                THEN 'plain' ELSE 'synced' END AS tipo_texto
    FROM tracks t LEFT JOIN lyrics l ON l.id=t.last_lyrics_id
    WHERE t.id>? AND t.id<=? ORDER BY t.id LIMIT ?
"""


def commit_batch(output, state, rows, predictions, inferences, index):
    counters = Counter(state["contagens"])
    portuguese = []
    review = []
    for row, prediction in zip(rows, predictions):
        decision = prediction["decisao"]
        counters[decision] += 1
        if decision not in ("pt_consistente", "revisar"):
            continue
        status, entity, method = index.lookup(row["artista"])
        if decision == "pt_consistente":
            counters["pt_"+status] += 1
            title = base_title(row["titulo"])
            # Sem titulo nao se agrupam varias obras diferentes do mesmo artista.
            group_key = (entity or "nome:"+artist_key(row["artista"])) + "\x1f" + (title or "id:"+str(row["track_id"]))
            group_id = hashlib.sha256(group_key.encode("utf-8")).hexdigest()[:32]
            text = plain_text(row["texto"], row["tipo_texto"])
            content_hash = hashlib.sha256(" ".join(clean_words(text)).encode("utf-8")).hexdigest()
            is_version = int(title != base_title_raw(row["titulo"]) or bool(re.search(
                r"\b(?:ao vivo|live|ac[uú]stic[oa]|remaster(?:ed)?)\b",row["album"] or "",re.I)))
            portuguese.append((row["track_id"],row["lyrics_id"],row["titulo"],row["artista"],
                row["album"],row["duracao"],prediction["palavras_letra"],prediction["score_letra"],
                prediction["score_pt_top3"],json.dumps(prediction["idiomas_trechos"]),
                json.dumps(prediction["scores_trechos"]),text,status,entity,method,title,group_id,is_version,content_hash))
        else:
            review.append((row["track_id"],row["lyrics_id"],row["titulo"],row["artista"],row["album"],
                prediction["palavras_letra"],prediction["idioma_letra"],prediction["score_letra"],
                prediction["score_pt_top3"],json.dumps(prediction["idiomas_trechos"]),
                json.dumps(prediction["scores_trechos"]),status,entity))
    updated = dict(state)
    updated.update({"ultimo_track_id": rows[-1]["track_id"], "atualizado_em": now(),
        "faixas_analisadas": state["faixas_analisadas"]+len(rows), "contagens": dict(counters),
        "textos_avaliados_sem_cache": state["textos_avaliados_sem_cache"]+inferences,
        "status": "em_andamento"})
    with output:
        output.executemany("INSERT INTO portugues VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", portuguese)
        output.executemany("INSERT INTO revisao_idioma VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", review)
        save_state(output, updated)
    return updated


def base_title_raw(title):
    from diagnosticar_selecao import normalize
    return normalize(title)


def group_music(output):
    """Agrupa versoes; separa conflitos fortes entre letras de mesmo artista/titulo."""
    with output:
        output.execute("DELETE FROM musicas")
        current = None
        group = []
        cursor = output.execute("SELECT * FROM portugues WHERE origem_status='br_referencia' ORDER BY grupo_id,track_id")

        def write_group(items):
            if not items:
                return
            representative = max(items, key=lambda row: (
                not row["versao_identificada"], min(row["palavras"],3000), row["score_letra"], -row["track_id"]))
            rep_words = None
            conflict = False
            for row in items:
                if row["texto_sha256"] == representative["texto_sha256"]:
                    continue
                if rep_words is None:
                    rep_words = set(clean_words(representative["letra"]))
                other = set(clean_words(row["letra"]))
                similarity = len(rep_words & other) / max(1,len(rep_words | other))
                if similarity < 0.5:
                    conflict = True
            output.execute("INSERT INTO musicas VALUES (?,?,?,?)", (
                representative["grupo_id"],representative["track_id"],len(items),int(conflict)))

        for row in cursor:
            if row["grupo_id"] != current:
                write_group(group)
                current = row["grupo_id"]
                group = []
            group.append(row)
        write_group(group)


def export_csv(output, folder):
    cursor = output.execute("""SELECT musica_id,track_id,lyrics_id,titulo,titulo_base,artista_canonico,
        artista,album,duracao,score_letra,palavras,quantidade_versoes,artista_ref,
        correspondencia,spotify_ids,mbids,fontes FROM base_brasileira ORDER BY artista_canonico,titulo""")
    destination = folder / "musicas_brasileiras.csv"
    temp = destination.with_suffix(".csv.tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow([column[0] for column in cursor.description])
        writer.writerows(cursor)
    temp.replace(destination)


def write_summary(output, folder, state, final=False, persist=True):
    summary = dict(state)
    summary["criterio_idioma"] = ">=60 palavras; pt >=0.90 no agregado e pt >=0.80 em cada um dos tres trechos; mesmo criterio do diagnostico."
    summary["criterio_brasil"] = "Nome/alias ou artista principal associado a entidade da referencia BR; origem desconhecida e homonimos separados."
    summary["criterio_versoes"] = "Artista resolvido + titulo-base; conflitos de letra separados. Correspondencia por nomes nao elimina todos os homonimos."
    summary["banco_resultados"] = str(folder / "base_brasileira.sqlite3")
    if final:
        summary["musicas_brasileiras_agrupadas"] = output.execute("SELECT count(*) FROM base_brasileira").fetchone()[0]
        summary["grupos_com_conflito_letra"] = output.execute("SELECT count(*) FROM musicas WHERE conflito_letra=1").fetchone()[0]
        summary["artistas_br_na_base"] = output.execute("SELECT count(DISTINCT artista_ref) FROM base_brasileira").fetchone()[0]
    if persist:
        atomic_json(folder / "resumo.json", summary)
    return summary


def run(args, source, output, catalog, folder):
    ensure_model(args.modelo)
    fingerprint = {"caminho": str(args.banco), "bytes": args.banco.stat().st_size,
                   "mtime_ns": args.banco.stat().st_mtime_ns}
    with args.modelo.open("rb") as stream:
        model_hash = hashlib.file_digest(stream,"sha256").hexdigest()
    config = {"versao": VERSION, "modelo_sha256": model_hash,
              "referencia_sha256": hashlib.sha256(args.artistas.read_bytes()).hexdigest()}
    state = load_state(output)
    if state and (state["origem"] != fingerprint or state["configuracao"] != config):
        raise ValueError("Origem, modelo ou referencia mudou. Use outra pasta de saida.")
    if state and state["status"] == "concluido":
        print("Varredura e agrupamento ja concluidos nesta pasta.", flush=True)
        return state
    index = ArtistIndex(catalog)
    if not index.entities:
        raise ValueError("A referencia de artistas esta vazia.")
    if not state:
        total = source.execute("SELECT count(*) FROM tracks").fetchone()[0]
        maximum = source.execute("SELECT coalesce(max(id),0) FROM tracks").fetchone()[0]
        state = {"origem": fingerprint, "configuracao": config,
            "iniciado_em": now(), "atualizado_em": now(), "status": "em_andamento",
            "ultimo_track_id": 0, "max_track_id": maximum, "total_faixas": total,
            "faixas_analisadas": 0, "textos_avaliados_sem_cache": 0, "contagens": {},
            "artistas_na_referencia": len(index.entities)}
        with output:
            output.executemany("INSERT INTO artistas_referencia VALUES (?,?,?,?,?)", [
                (item["id"],item["nome"],json.dumps(item["spotify_ids"]),json.dumps(item["mbids"]),
                 json.dumps(item["fontes"])) for item in catalog["artistas"]])
            save_state(output,state)
    read_cursor = state["ultimo_track_id"]
    read_count = 0
    pending = deque()
    tick = time.monotonic()
    initial_count = state["faixas_analisadas"]
    last_report = tick
    print(f"Varredura completa por LETRA. Retomada depois de ID {read_cursor:,}; {state['faixas_analisadas']:,}/{state['total_faixas']:,} faixas.\nProcessos: {args.processos}; referencia: {len(index.entities):,} artistas.", flush=True)
    stopped = False
    if args.processos == 1:
        init_worker(str(args.modelo))
        pool = None
    else:
        pool = ProcessPoolExecutor(max_workers=args.processos, initializer=init_worker, initargs=(str(args.modelo),True))
    try:
        exhausted = False
        while not exhausted or pending:
            while not exhausted and len(pending) < max(1,args.processos*2):
                size = min(args.lote,args.limite-read_count) if args.limite else args.lote
                if size <= 0:
                    exhausted = True
                    break
                rows = [dict(row) for row in source.execute(SQL_BATCH,(read_cursor,state["max_track_id"],size))]
                if not rows:
                    exhausted = True
                    break
                read_cursor = rows[-1]["track_id"]
                read_count += len(rows)
                future = pool.submit(process_batch,rows) if pool else process_batch(rows)
                pending.append((rows,future))
            if not pending:
                break
            rows,future = pending.popleft()
            predictions,inferences = future.result() if pool else future
            state = commit_batch(output,state,rows,predictions,inferences,index)
            current = time.monotonic()
            if current-last_report >= 10:
                rate = (state["faixas_analisadas"]-initial_count)/max(.001,current-tick)
                print(f"{state['faixas_analisadas']:,}/{state['total_faixas']:,}"
                      f" ({100*state['faixas_analisadas']/max(1,state['total_faixas']):.1f}%) |"
                      f" PT: {state['contagens'].get('pt_consistente',0):,} |"
                      f" PT+BR: {state['contagens'].get('pt_br_referencia',0):,} | {rate:,.0f} faixas/s", flush=True)
                write_summary(output,folder,state)
                last_report = current
    except KeyboardInterrupt:
        stopped = True
        print("\nInterrompido. O ultimo lote confirmado sera retomado ao repetir o comando.", flush=True)
    finally:
        if pool:
            for _,future in pending:
                future.cancel()
            pool.shutdown(wait=True,cancel_futures=True)
    # O banco e a fonte sao a autoridade apos uma interrupcao durante um commit.
    state = load_state(output)
    remaining = source.execute("SELECT 1 FROM tracks WHERE id>? AND id<=? LIMIT 1",
                               (state["ultimo_track_id"],state["max_track_id"])).fetchone()
    if remaining or stopped:
        state["status"] = "pausado"
    else:
        state["status"] = "agrupando"
    state["atualizado_em"] = now()
    with output:
        save_state(output,state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", type=Path, default=DEFAULT_DB)
    parser.add_argument("--saida", type=Path, default=ROOT/"resultados_brasileiros")
    parser.add_argument("--modelo", type=Path, default=ROOT/"modelos/lid.176.bin")
    parser.add_argument("--artistas", type=Path, default=ROOT/"referencias_artistas/artistas_br.json")
    parser.add_argument("--processos", type=int, default=4)
    parser.add_argument("--lote", type=int, default=1000)
    parser.add_argument("--limite", type=int, default=0, help="Novas faixas nesta execucao; 0=tudo.")
    parser.add_argument("--resumo", action="store_true")
    parser.add_argument("--exportar", action="store_true", help="Regera o CSV apos agrupamento, sem varrer.")
    args = parser.parse_args()
    if args.processos < 1 or args.lote < 1 or args.limite < 0:
        parser.error("Use processos e lote positivos, limite >=0.")
    args.banco = args.banco.resolve()
    args.modelo = args.modelo.resolve()
    args.artistas = args.artistas.resolve()
    folder = args.saida.resolve()
    db_path = folder/"base_brasileira.sqlite3"
    if db_path == args.banco:
        parser.error("Saida precisa ser diferente do dump.")
    if args.resumo or args.exportar:
        if not db_path.is_file():
            parser.error("Resultados ainda nao existem nesta pasta.")
        with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True)) as output:
            state = load_state(output)
            if not state:
                parser.error("Nao existe execucao salva nesta pasta.")
            print(json.dumps(write_summary(output,folder,state,state["status"]=="concluido",persist=False),ensure_ascii=False,indent=2))
            if args.exportar:
                if state["status"] != "concluido":
                    parser.error("O CSV final depende da conclusao da varredura e agrupamento.")
                export_csv(output,folder)
        return 0
    if not args.artistas.is_file():
        parser.error("Prepare a referencia primeiro: python preparar_artistas_br.py")
    catalog = json.loads(args.artistas.read_text(encoding="utf-8"))
    folder.mkdir(parents=True,exist_ok=True)
    with closing(read_only(args.banco)) as source, closing(open_output(db_path)) as output:
        state = run(args,source,output,catalog,folder)
        if state["status"] == "agrupando":
            print("Agrupando versoes e separando conflitos de letra...",flush=True)
            group_music(output)
            state["status"] = "concluido"
            state["atualizado_em"] = now()
            with output:
                save_state(output,state)
        summary = write_summary(output,folder,state,state["status"]=="concluido")
        if state["status"] == "concluido":
            export_csv(output,folder)
        print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
        print(f"Consulte: {folder}",flush=True)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError,ValueError,sqlite3.Error) as exc:
        print(f"ERRO: {exc}",file=sys.stderr)
        sys.exit(1)
