"""Consolida todos os grupos LRCLIB com os anos e gêneros já encontrados."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing, ExitStack
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from enriquecer_musicbrainz import ROOT, source_connection, source_fingerprint, valid_date


BANCO = ROOT / "resultados_brasileiros/base_brasileira.sqlite3"
MUSICBRAINZ = ROOT / "resultados_musicbrainz/metadados_musicbrainz.csv"
KAGGLE = ROOT / "resultados_cruzamento_spotify/musicas_unicas_por_artista.csv"
DOCUMENTOS = ROOT / "docs/historico/amostra_documentada.csv"
SAIDA = ROOT / "resultados_base_metadados"


def ler_indice(caminho, chave, campos, filtrar=lambda _: True):
    indice = {}
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")
        for linha in leitor:
            if not filtrar(linha):
                continue
            ident = linha[chave]
            if not ident or ident in indice:
                raise ValueError(f"ID ausente ou repetido em {caminho.name}: {ident!r}")
            indice[ident] = {campo: linha[campo] for campo in campos}
    return indice


def lista_campo(linha, campo):
    itens = json.loads(linha.get(campo) or "[]")
    if not isinstance(itens, list):
        raise ValueError(f"O campo {campo} precisa conter uma lista JSON.")
    return itens


def consolidar(mb, kg, doc):
    data_mb = mb.get("data_lancamento") or None
    data_validada = valid_date(data_mb)
    ano_mb = data_validada["ano"] if data_validada else None
    ano_kg = int(kg["year"]) if kg.get("year") else None
    if ano_mb is not None:
        ano, fonte_ano = ano_mb, "musicbrainz_lancamento_gravacao"
    elif ano_kg is not None:
        ano, fonte_ano = ano_kg, "kaggle_ano_informado"
    else:
        ano, fonte_ano = None, None

    genero_gravacao = lista_campo(mb, "generos_gravacao")
    genero_artista = lista_campo(mb, "generos_artista")
    genero_kaggle = lista_campo(kg, "generos_kaggle")
    if genero_gravacao:
        generos, fonte_genero = genero_gravacao, "musicbrainz_gravacao"
    elif genero_kaggle:
        generos, fonte_genero = genero_kaggle, "kaggle_faixa"
    elif genero_artista:
        generos, fonte_genero = genero_artista, "musicbrainz_artista"
    else:
        generos, fonte_genero = [], None
    if ano is None:
        cobertura = "somente_genero" if generos else "sem_ano_e_genero"
    else:
        cobertura = "ano_e_genero" if generos else "somente_ano"

    return {
        "ano": ano, "decada": ano // 10 * 10 if ano is not None else None,
        "fonte_ano": fonte_ano, "generos": generos, "fonte_genero": fonte_genero,
        "cobertura": cobertura,
        "ano_lancamento_musicbrainz": ano_mb, "data_lancamento_musicbrainz": data_mb,
        "mbid_gravacao": mb.get("mbid_gravacao") or None,
        "url_musicbrainz": mb.get("fonte_data") or None,
        "url_genero_musicbrainz": mb.get("fonte_genero") or None,
        "status_musicbrainz": mb.get("status"),
        "metodo_match_musicbrainz": mb.get("metodo_correspondencia") or None,
        "ano_kaggle": ano_kg, "anos_kaggle": lista_campo(kg, "anos_kaggle"),
        "track_id_kaggle": kg.get("track_id") or None,
        "generos_gravacao_musicbrainz": genero_gravacao,
        "generos_artista_musicbrainz": genero_artista, "generos_kaggle": genero_kaggle,
        "ano_composicao_candidato": int(doc["ano_composicao_documentado"]) if doc else None,
        "url_composicao_candidata": doc.get("fonte_data"),
        "status_composicao_candidata": doc.get("status_vinculo"),
    }


def ordem(contagem):
    return dict(sorted(contagem.items()))


def atualizar(banco, caminho_mb, caminho_kg, caminho_docs, saida, com_letras=True):
    fontes = {"lrclib": banco, "musicbrainz": caminho_mb, "kaggle": caminho_kg, "acervos": caminho_docs}
    origens = {nome: source_fingerprint(caminho) for nome, caminho in fontes.items()}
    csv.field_size_limit(10_000_000)
    mb = ler_indice(caminho_mb, "musica_id", (
        "status", "data_lancamento", "mbid_gravacao", "fonte_data", "fonte_genero",
        "metodo_correspondencia", "generos_gravacao", "generos_artista"
    ))
    kg = ler_indice(caminho_kg, "musica_id_lrclib", ("year", "anos_kaggle", "track_id", "generos_kaggle"))
    docs = ler_indice(caminho_docs, "musica_id_lrclib", (
        "ano_composicao_documentado", "fonte_data", "status_vinculo"
    ))
    colunas = ("musica_id", "track_id", "lyrics_id", "titulo", "titulo_base", "artista_canonico",
               "artista_ref", "album", "duracao", "quantidade_versoes")
    colunas_letra = ",letra" if com_letras else ""
    sql = f"SELECT {','.join(colunas)}{colunas_letra} FROM base_brasileira ORDER BY musica_id"
    contagens = Counter()
    anos = Counter()
    generos = Counter()
    status_mb = Counter()
    decadas = defaultdict(Counter)
    artistas_decada = defaultdict(set)
    por_decada_genero = Counter()
    vistos = set()
    composicoes = 0
    minimo, maximo = None, None
    saida.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=saida, prefix=".consolidando-") as dir_tmp:
        temp = Path(dir_tmp)
        with ExitStack() as stack:
            db = stack.enter_context(closing(source_connection(banco)))
            csv_out = stack.enter_context((temp / "base_brasileira_metadados.csv").open(
                "w", encoding="utf-8-sig", newline=""
            ))
            gz_out = stack.enter_context(gzip.open(
                temp / "base_brasileira_letras.jsonl.gz", "wt", encoding="utf-8", compresslevel=3
            )) if com_letras else None
            campos_meta = list(consolidar({}, {}, {}))
            writer = csv.DictWriter(csv_out, fieldnames=[*colunas, *campos_meta], delimiter=";")
            writer.writeheader()
            for origem in db.execute(sql):
                row = dict(origem)
                letra = row.pop("letra", None)
                ident = row["musica_id"]
                if ident in vistos:
                    raise ValueError(f"Grupo duplicado no LRCLIB: {ident}")
                vistos.add(ident)
                meta = consolidar(mb.get(ident, {}), kg.get(ident, {}), docs.get(ident, {}))
                registro = {**row, **meta}
                writer.writerow({
                    k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
                    for k, v in registro.items()
                })
                if gz_out:
                    if not letra or not letra.strip():
                        raise ValueError(f"Letra ausente no grupo {ident}.")
                    gz_out.write(json.dumps({**registro, "letra": letra}, ensure_ascii=False) + "\n")
                contagens[meta["cobertura"]] += 1
                composicoes += int(meta["ano_composicao_candidato"] is not None)
                status_mb[meta["status_musicbrainz"] or "ausente"] += 1
                if meta["fonte_genero"]:
                    generos[meta["fonte_genero"]] += 1
                ano, decada = meta["ano"], meta["decada"]
                if ano is not None:
                    minimo = ano if minimo is None else min(minimo, ano)
                    maximo = ano if maximo is None else max(maximo, ano)
                    anos[meta["fonte_ano"]] += 1
                    decadas[decada]["com_ano"] += 1
                    decadas[decada][meta["fonte_ano"]] += 1
                    if meta["generos"]:
                        decadas[decada]["com_ano_e_genero"] += 1
                        artistas_decada[decada].add(row["artista_ref"])
                        for genero in set(meta["generos"]):
                            por_decada_genero[decada, genero, meta["fonte_genero"]] += 1
                if len(vistos) % 50000 == 0:
                    print(f"{len(vistos):,} grupos exportados.", flush=True)
        if not vistos or any(set(i) - vistos for i in (mb, kg, docs)):
            raise ValueError("As fontes externas contêm IDs ausentes na base LRCLIB.")
        if origens != {nome: source_fingerprint(caminho) for nome, caminho in fontes.items()}:
            raise ValueError("Uma das fontes mudou durante a exportação. Rode novamente.")
        cobertura = [{"decada": d, "com_ano": c["com_ano"], "com_ano_e_genero": c["com_ano_e_genero"],
                      "artistas_com_ano_e_genero": len(artistas_decada[d]),
                      "ano_musicbrainz": c["musicbrainz_lancamento_gravacao"],
                      "ano_kaggle": c["kaggle_ano_informado"]} for d, c in sorted(decadas.items())]
        campos = ("decada", "com_ano", "com_ano_e_genero", "artistas_com_ano_e_genero", "ano_musicbrainz", "ano_kaggle")
        with (temp / "cobertura_por_decada.csv").open("w", encoding="utf-8-sig", newline="") as arquivo:
            writer = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
            writer.writeheader()
            writer.writerows(cobertura)
        with (temp / "cobertura_por_decada_genero.csv").open("w", encoding="utf-8-sig", newline="") as arquivo:
            writer = csv.writer(arquivo, delimiter=";")
            writer.writerow(("decada", "genero", "fonte_genero", "grupos"))
            for (decada, genero, fonte), quantidade in sorted(por_decada_genero.items()):
                writer.writerow((decada, genero, fonte, quantidade))
        resumo = {
            "registros": len(vistos), "com_ano": sum(anos.values()), "com_genero": sum(generos.values()),
            "com_ano_e_genero": contagens["ano_e_genero"], "contagens": ordem(contagens),
            "ano_min": minimo, "ano_max": maximo, "ano_por_fonte": ordem(anos),
            "genero_por_fonte": ordem(generos), "por_decada": cobertura,
            "status_musicbrainz": ordem(status_mb), "composicao_candidatos_documentais": composicoes,
            "origens": origens, "exportou_letras": com_letras,
        }
        (temp / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for nome in ("base_brasileira_metadados.csv", "base_brasileira_letras.jsonl.gz",
                     "cobertura_por_decada.csv", "cobertura_por_decada_genero.csv", "resumo.json"):
            if (temp / nome).exists():
                (temp / nome).replace(saida / nome)
    print(f"{len(vistos):,} grupos | {resumo['com_ano']:,} com ano | {resumo['com_genero']:,} com gênero"
          f" | {resumo['com_ano_e_genero']:,} com ambos\n{saida}", flush=True)
    return resumo


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", type=Path, default=BANCO)
    parser.add_argument("--musicbrainz", type=Path, default=MUSICBRAINZ)
    parser.add_argument("--kaggle", type=Path, default=KAGGLE)
    parser.add_argument("--acervos", type=Path, default=DOCUMENTOS)
    parser.add_argument("--saida", type=Path, default=SAIDA)
    parser.add_argument("--so-csv", action="store_true", help="Atualiza o CSV e o resumo em uma pasta sem a exportação de letras.")
    args = parser.parse_args()
    pasta = args.saida.resolve()
    if args.so_csv and (pasta / "base_brasileira_letras.jsonl.gz").exists():
        parser.error("Para --so-csv, informe outra pasta em --saida para manter as exportações sincronizadas.")
    atualizar(args.banco.resolve(), args.musicbrainz.resolve(), args.kaggle.resolve(), args.acervos.resolve(),
              pasta, com_letras=not args.so_csv)
