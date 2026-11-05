"""Baixa e consolida referencias publicas de artistas associados ao Brasil."""
from collections import defaultdict
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
QUERY = '''SELECT DISTINCT ?artist ?artistLabel ?spotify ?mbid ?alias WHERE {
 { ?artist wdt:P27 wd:Q155. } UNION { ?artist wdt:P495 wd:Q155. }
 ?artist (wdt:P1902|wdt:P434) ?identifier.
 OPTIONAL { ?artist wdt:P1902 ?spotify. }
 OPTIONAL { ?artist wdt:P434 ?mbid. }
 OPTIONAL { ?artist skos:altLabel ?alias. FILTER(LANG(?alias) IN ("pt","en")) }
 SERVICE wikibase:label { bd:serviceParam wikibase:language "pt,en". }
}'''


def fetch_json(url, target):
    if target.is_file():
        return json.loads(target.read_text(encoding="utf-8"))
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={
                "User-Agent": "LRCLIBBrazilStudy/1.0 (local university research; https://lrclib.net)",
                "Accept": "application/json",
            })
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.load(response)
            temp = target.with_suffix(".tmp")
            temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            temp.replace(target)
            return data
        except (OSError, ValueError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and 400 <= exc.code < 500 and exc.code != 429:
                raise ValueError(f"HTTP {exc.code}: {exc.read(2000).decode('utf-8','replace')}") from exc
            if attempt == 3:
                raise
            print(f"Nova tentativa em {2**attempt}s: {exc}", flush=True)
            time.sleep(2**attempt)


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    wd_url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": QUERY, "format": "json"})
    wd = fetch_json(wd_url, folder / "wikidata_br.json")
    entities = {}
    mb_to_wd = {}
    for row in wd["results"]["bindings"]:
        qid = row["artist"]["value"].rsplit("/", 1)[-1]
        item = entities.setdefault("wd:"+qid, {
            "id": "wd:"+qid, "nome": row["artistLabel"]["value"], "aliases": set(),
            "mbids": set(), "spotify_ids": set(), "fontes": set(),
        })
        item["aliases"].add(row["artistLabel"]["value"])
        if "alias" in row:
            item["aliases"].add(row["alias"]["value"])
        if "mbid" in row:
            mbid = row["mbid"]["value"]
            item["mbids"].add(mbid)
            mb_to_wd[mbid] = item["id"]
        if "spotify" in row:
            item["spotify_ids"].add(row["spotify"]["value"])
        item["fontes"].add("https://www.wikidata.org/wiki/"+qid)
    print(f"Wikidata: {len(entities):,} entidades com cidadania/origem BR.", flush=True)
    unique_mb = set()
    expected = 0

    def partition(prefix):
        # A API limita cada busca a 500 resultados. Prefixos disjuntos de UUID
        # permitem paginar o catalogo sem ultrapassar esse limite.
        offset = 0
        count = None
        artists = []
        while count is None or offset < count:
            params = {"query": f"country:BR AND arid:{prefix}*", "fmt": "json", "limit": 100, "offset": offset}
            target = folder / f"musicbrainz_br_arid_{prefix}_{offset:05d}.json"
            if not target.is_file():
                time.sleep(1.1)
            data = fetch_json("https://musicbrainz.org/ws/2/artist/?"+urllib.parse.urlencode(params), target)
            count = data["count"]
            if count > 500:
                return [item for digit in "0123456789abcdef" for item in partition(prefix+digit)]
            if not data["artists"] and offset < count:
                raise ValueError(f"Pagina vazia inesperada: {prefix}, {offset}.")
            artists.extend(data["artists"])
            offset += len(data["artists"])
        return artists

    for number in range(256):
        artists = partition(f"{number:02x}")
        expected += len(artists)
        for artist in artists:
            if artist.get("country") != "BR":
                continue
            mbid = artist["id"]
            unique_mb.add(mbid)
            key = mb_to_wd.get(mbid, "mb:"+mbid)
            item = entities.setdefault(key, {
                "id": key, "nome": artist["name"], "aliases": set(),
                "mbids": set(), "spotify_ids": set(), "fontes": set(),
            })
            item["mbids"].add(mbid)
            item["aliases"].add(artist["name"])
            for alias in artist.get("aliases", []):
                item["aliases"].add(alias["name"])
            item["fontes"].add("https://musicbrainz.org/artist/"+mbid)
        if (number+1) % 16 == 0:
            print(f"MusicBrainz: {number+1}/256 particoes; {len(unique_mb):,} IDs distintos.", flush=True)
    items = []
    for item in entities.values():
        items.append({key: sorted(value) if isinstance(value, set) else value for key, value in item.items()})
    catalog = {
        "obtido_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "criterio": "Wikidata: P27=Brasil ou P495=Brasil e ID musical; MusicBrainz: country=BR no artista.",
        "limites": "Referencia incompleta; correspondencia por nome/alias pode ter homonimos. country no MusicBrainz e associacao do artista ao pais, nao certificacao de cidadania.",
        "wikidata_consulta": QUERY, "musicbrainz_registros_esperados": expected,
        "musicbrainz_ids_distintos": len(unique_mb), "artistas": items,
    }
    temp = folder / "artistas_br.json.tmp"
    temp.write_text(json.dumps(catalog, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    temp.replace(folder / "artistas_br.json")
    print(f"Referencia pronta: {len(items):,} entidades. {folder/'artistas_br.json'}", flush=True)
    return catalog


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", type=Path, default=ROOT / "referencias_artistas")
    prepare(parser.parse_args().saida)
