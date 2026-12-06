import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VIZ = ROOT / "apresentacao"
RESULTADO = ROOT / "resultados_topicos" / "exploracao_visual"
FAIXAS = ["1970–79", "1980–89", "1990–99", "2000–09", "2010–19", "2020–26"]


def bloco(data, id, grafico=False):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    attr = " data-viz-chart" if grafico else ""
    return f'<script type="application/json" id="{id}"{attr}>{payload}</script>'


def scatter(modo, codigo, grupo, pontos):
    rows = []
    for status in ("Outras letras", "Ruído", "Em destaque"):
        for p in pontos:
            marca = "Em destaque" if p["topico"] == codigo else "Ruído" if p["topico"] == "-1" else "Outras letras"
            if marca != status:
                continue
            nome = f"{p['titulo'][:106]} · {p['artista']} · {p['ano']}" if marca == "Em destaque" else marca
            rows.append([float(p["x"]), float(p["y"]), marca, nome])
    return {
        "id": f"letras-{modo}-{codigo}-mapa", "title": "Mapa das letras", "height": 310,
        "summary": f"Projeção UMAP em duas dimensões com destaque para {grupo['nome']}.",
        "spec": {"type": "scatter", "x": "x", "y": "y", "series": "grupo", "xLabel": "UMAP 1", "yLabel": "UMAP 2",
                 "startAtZero": False,
                 "colors": {"Outras letras": "var(--secondary)", "Ruído": "var(--chart-4)", "Em destaque": "var(--chart-1)"}},
        "columns": ["x", "y", "grupo", "name"], "rows": rows,
    }


def linha(modo, codigo, grupo):
    rows = []
    for fonte, serie in (("Consolidada", grupo["serie"]), ("MusicBrainz", grupo["bases"]["MusicBrainz"])):
        for faixa, (_, taxa, n, total) in zip(FAIXAS, serie, strict=True):
            rows.append([faixa, n / total, fonte, n, total])
    return {
        "id": f"letras-{modo}-{codigo}-tempo", "title": "Participação por década", "height": 310,
        "summary": f"Comparação entre a base consolidada e os registros datados pelo MusicBrainz para {grupo['nome']}.",
        "spec": {"type": "line", "x": "faixa", "y": "proporcao", "series": "fonte", "yLabel": "% no grupo", "showLegend": True,
                 "valueFormat": {"style": "percent", "maximumFractionDigits": 2},
                 "tooltipFields": [{"field": "n", "label": "No grupo"}, {"field": "total", "label": "Registros da faixa"}],
                 "colors": {"Consolidada": "var(--chart-1)", "MusicBrainz": "var(--chart-2)"}},
        "columns": ["faixa", "proporcao", "fonte", "n", "total"], "rows": rows,
    }


def main():
    fonte = json.loads((RESULTADO / "dados_visuais.json").read_text(encoding="utf-8"))
    template = (Path(__file__).with_name("explorar-topicos-molde.html")).read_text(encoding="utf-8")
    notas = {
        "integral": "Projeção dos vetores E5 das letras integrais com os grupos revisados. Os casos em revisão de transcrição entram nos denominadores.",
        "exploratorio": "Projeção dos vetores E5 de até cinco versos. O ensaio deixou 78,91% dos registros fora dos grupos.",
    }
    meta, blocos = {}, []
    for modo, info in fonte.items():
        resumo_grupos = {}
        pontos = info["pontos"]
        for id, g in info["quadros"].items():
            cg, cl = scatter(modo, id, g, pontos), linha(modo, id, g)
            assert {len(cg["rows"]), len(pontos)} == {len(pontos)} and len(cl["rows"]) == 12
            assert sum(p[2] == "Em destaque" for p in cg["rows"]) > 0
            blocos.extend(bloco(c, c["id"], grafico=True) for c in (cg, cl))
            resumo_grupos[id] = {k: g[k] for k in ("nome", "descricao", "exemplos")}
            resumo_grupos[id].update(inicio=g["serie"][0][1]/100, fim=g["serie"][-1][1]/100,
                                    total=sum(x[2] for x in g["serie"]))
        meta[modo] = {"nota": notas[modo], "grupos": resumo_grupos, "amostra": len(pontos)}
    partes = "\n  ".join([bloco(meta, "letras-dados"), *blocos])
    html = template.replace("<!-- DADOS_DOS_GRAFICOS -->", partes)
    assert len(html.encode()) < 1_000_000 and "DADOS_DOS_GRAFICOS" not in html
    VIZ.mkdir(parents=True, exist_ok=True)
    destino = VIZ / "painel_topicos.html"
    destino.write_text(html, encoding="utf-8")
    print(destino, len(blocos), len(html.encode()))


if __name__ == "__main__":
    main()
