"""Prepare the public aggregates used by the dashboard."""

import csv
import json
from collections import Counter
from pathlib import Path
from shutil import copyfile

SITE = Path(__file__).resolve().parent
ROOT = SITE.parents[1]
REVIEW = ROOT / "resultados_topicos/revisao_metodologica"
FIGURES = ROOT / "resultados_topicos/exploracao_visual"
MODES = {"exploratorio": "umap_loreane", "integral": "integral_revisado"}
YEARS = range(1970, 2027)


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=";"))


def counts_by_year(counts, origin, topic=None):
    return [counts[(year, origin, topic)] for year in YEARS]


def build():
    data = json.loads((ROOT / "scripts_visuais/dados_deck_120.json").read_text(encoding="utf-8"))
    totals = None
    for mode, directory in MODES.items():
        rows = read_rows(REVIEW / directory / "atribuicoes.csv")
        assert len(rows) == len({row["musica_id"] for row in rows}) == 34_528
        years = Counter()
        for row in rows:
            year = int(row["ano"])
            origin = {"musicbrainz_lancamento_gravacao": "mb", "kaggle_ano_informado": "kg"}[row["fonte_ano"]]
            years[(year, origin, None)] += 1
            years[(year, origin, row["topico"])] += 1
        coverage = {origin: counts_by_year(years, origin) for origin in ("mb", "kg")}
        assert totals is None or coverage == totals
        totals = coverage

        model = data["rodadas"][mode]
        groups = model["grupos"]
        if mode == "integral":
            groups["-2"] = {
                "nome": "Revisão de transcrição",
                "descricao": "Registros isolados para revisão porque marcas do intérprete influenciaram o agrupamento.",
                "exemplos": "",
                "n": 80,
                "bases": {"Por texto distinto": []},
            }
        for topic, group in groups.items():
            group["contagens"] = {origin: counts_by_year(years, origin, topic) for origin in ("mb", "kg")}
            assert group["n"] == sum(sum(values) for values in group["contagens"].values())
            for key in ("mapa", "anual", "movel", "serie", "pico", "principal", "topArtistasFaixa"):
                group.pop(key, None)
            group["bases"] = {"Por texto distinto": group["bases"]["Por texto distinto"]}
        if mode == "integral":
            text_rows = read_rows(REVIEW / directory / "por_decada_textos.csv")
            groups["-2"]["bases"]["Por texto distinto"] = [
                [int(r["inicio"]), float(r["percentual"]), int(r["textos"]), int(r["total"])]
                for r in text_rows if r["topico"] == "-2"
            ]
        model["amostra"] = [
            [round(float(r["x"]), 3), round(float(r["y"]), 3), r["topico"], r["titulo"], r["artista"], int(r["ano"])]
            for r in read_rows(FIGURES / f"mapa_{mode}.csv")
        ]
        model.pop("fundo", None)
        model.pop("pontos", None)

    assert [sum(values) for values in totals.values()] == [21_359, 13_169]
    assert all(totals["mb"][i] + totals["kg"][i] == data["totais_ano"][str(y)] for i, y in enumerate(YEARS))
    data["cobertura_anual"] = totals
    data["total_artistas"] = 1_064
    data["total_textos"] = 29_376
    data.pop("totais_ano")
    volume = data["rodadas"]["exploratorio"]["grupos"]
    assert sum(volume["5"]["contagens"]["mb"][:10]) == 31
    assert sum(volume["5"]["contagens"]["mb"][-7:]) + sum(volume["5"]["contagens"]["kg"][-7:]) == 179
    serialized = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    (SITE / "dist/data.js").write_text(f"window.LETRAS_DATA = {serialized};\n", encoding="utf-8")
    for gif in ("danca_e_paisagens.gif", "mapas_dos_topicos.gif"):
        copyfile(FIGURES / gif, SITE / "dist" / gif)
    copyfile(ROOT / "output/pdf/Relatorio_metodologico_letras_1970_2026.pdf", SITE / "dist/relatorio-metodologico.pdf")
    copyfile(ROOT / "apresentacao/O_que_dizem_as_letras_brasileiras_1970_2026.pptx", SITE / "dist/apresentacao-1970-2026.pptx")


if __name__ == "__main__":
    build()
