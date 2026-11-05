"""Audita uma amostra aleatoria da selecao por titulo, sem alterar a base.

Este diagnostico avalia idioma; nao determina nacionalidade do artista.
"""
import argparse
from collections import Counter
import html
import json
from pathlib import Path
import random
import re
import sqlite3
import sys
import time
import unicodedata

ROOT = Path(__file__).resolve().parent
WORDS = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
VERSIONS = re.compile(
    r"^(?:ao vivo|live|acoustic|ac[uú]stic[oa]|unplugged|remaster(?:ed)?|"
    r"remasterizad[oa]|remix|radio edit|album version|single version|mono|stereo|"
    r"\d{4}\s+(?:digital\s+)?remaster(?:ed)?)(?:\b.*)?$", re.I)


def normalize(value):
    value = unicodedata.normalize("NFKC", value or "").casefold()
    return " ".join(re.sub(r"[^\w\s]", " ", value).split())


def base_title(title):
    title = unicodedata.normalize("NFKC", title or "").strip()
    # Remove so qualificadores de versao reconhecidos, preservando outros parenteses.
    for _ in range(3):
        bracket = re.search(r"\s*[\[(]([^\[\]()]+)[\])]\s*$", title)
        suffix = re.search(r"\s+[-–—]\s+(.+)$", title)
        match = bracket if bracket and VERSIONS.fullmatch(bracket[1]) else suffix
        if not match or not VERSIONS.fullmatch(match[1]):
            break
        title = title[:match.start()].rstrip()
    return normalize(title)


def clean_words(text):
    text = html.unescape(text or "")
    text = re.sub(r"\[[^\]\n]*\]", " ", text)
    text = re.sub(r"<\d{1,3}:\d{2}(?:[.:]\d+)?>", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    return WORDS.findall(text.casefold())


def texts_for(words):
    if not words:
        return ["sem texto"] * 4
    third = max(1, len(words) // 3)
    parts = [words[:third], words[third:2*third], words[2*third:]]
    # Ate 900 palavras no agregado, distribuidas ao longo da letra.
    windows = []
    for part in parts:
        if not part:
            part = words
        start = max(0, (len(part) - 300) // 2)
        windows.append(" ".join(part[start:start+300]))
    return [" ".join(windows), *windows]


def classify(model, records):
    words = [clean_words(row["letra"] if row["letra"] and row["letra"].strip()
                         else row["letra_sincronizada"]) for row in records]
    inputs = [text for item in words for text in texts_for(item)]
    labels, scores = model.predict(inputs, k=3)
    result = []
    for index, (row, tokens) in enumerate(zip(records, words)):
        start = 4 * index
        top = labels[start][0].removeprefix("__label__")
        top_score = min(1.0, float(scores[start][0]))
        pt_score = next((min(1.0, float(score)) for label, score in zip(labels[start], scores[start])
                         if label == "__label__pt"), 0.0)
        segment_labels = [labels[start+j][0].removeprefix("__label__") for j in (1, 2, 3)]
        segment_scores = [min(1.0, float(scores[start+j][0])) for j in (1, 2, 3)]
        consistent = all(lang == "pt" and score >= 0.8
                         for lang, score in zip(segment_labels, segment_scores))
        if len(tokens) >= 60 and top == "pt" and top_score >= 0.90 and consistent:
            decision = "pt_consistente"
        elif len(tokens) >= 60 and top != "pt" and top_score >= 0.8 and "pt" not in segment_labels:
            decision = "outro_idioma"
        else:
            decision = "revisar"
        result.append({
            "track_id": row["track_id"], "titulo": row["titulo"], "artista": row["artista"],
            "album": row["album"], "score_titulo": row["score_titulo"],
            "palavras_letra": len(tokens), "idioma_letra": top, "score_letra": top_score,
            "score_pt_top3": pt_score, "idiomas_trechos": segment_labels,
            "scores_trechos": segment_scores, "decisao": decision,
        })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", type=Path, default=ROOT / "resultados_titulos/resultados.sqlite3")
    parser.add_argument("--modelo", type=Path, default=ROOT / "modelos/lid.176.bin")
    parser.add_argument("--saida", type=Path, default=ROOT / "diagnostico_titulos")
    parser.add_argument("--amostra", type=int, default=10000)
    parser.add_argument("--semente", type=int, default=20261105)
    args = parser.parse_args()
    if args.amostra < 1:
        parser.error("A amostra precisa ser positiva.")
    import fasttext
    tick = time.monotonic()
    source = sqlite3.connect(args.banco.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    source.row_factory = sqlite3.Row
    source.execute("PRAGMA query_only=ON")
    ids = []
    raw_pairs = Counter()
    normalized_pairs = Counter()
    total = 0
    for row in source.execute("SELECT track_id,titulo,titulo_chave,artista,tem_letra FROM candidatas ORDER BY track_id"):
        total += 1
        raw_pairs[(row["artista"], row["titulo_chave"])] += 1
        normalized_pairs[(normalize(row["artista"]), base_title(row["titulo"]))] += 1
        if row["tem_letra"]:
            ids.append(row["track_id"])
    chosen = sorted(random.Random(args.semente).sample(ids, min(args.amostra, len(ids))))
    model = fasttext.load_model(str(args.modelo))
    results = []
    for offset in range(0, len(chosen), 250):
        part = chosen[offset:offset+250]
        placeholders = ",".join("?" for _ in part)
        rows = source.execute(f"SELECT * FROM candidatas WHERE track_id IN ({placeholders}) ORDER BY track_id", part).fetchall()
        results.extend(classify(model, rows))
        print(f"Amostra avaliada: {len(results):,}/{len(chosen):,}", flush=True)
    decisions = Counter(row["decisao"] for row in results)
    languages = Counter(row["idioma_letra"] for row in results)
    summary = {
        "origem": str(args.banco.resolve()), "total_selecao_titulos": total,
        "com_letra": len(ids), "pares_artista_titulo_originais": len(raw_pairs),
        "registros_excedentes_mesmo_artista_titulo": total-len(raw_pairs),
        "pares_normalizados_estimativa": len(normalized_pairs),
        "grupos_com_mais_de_um_registro": sum(count > 1 for count in raw_pairs.values()),
        "amostra": len(chosen), "semente": args.semente,
        "metodo_amostragem": "Amostra aleatoria simples, sem reposicao, dos registros com letra; nao de musicas unicas.",
        "decisoes_automaticas": dict(decisions), "idiomas_top1_letra": dict(languages),
        "titulos_score90_mas_letra_outro_idioma": sum(row["score_titulo"] >= .9 and row["decisao"] == "outro_idioma" for row in results),
        "limites": "Diagnostico automatico, nao mede acuracia. Nacionalidade nao verificada. Agrupamento normalizado e apenas uma estimativa, nao identidade confirmada.",
        "segundos": time.monotonic()-tick,
    }
    args.saida.mkdir(parents=True, exist_ok=True)
    (args.saida / "resumo_diagnostico.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    with (args.saida / "amostra_classificada.jsonl").open("w", encoding="utf-8") as stream:
        for row in results:
            stream.write(json.dumps(row, ensure_ascii=False)+"\n")
    source.close()
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
