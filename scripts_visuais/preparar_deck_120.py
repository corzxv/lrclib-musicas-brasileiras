import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

from explorar_letras import MARCADORES, dados, normalizar


ROOT = Path(__file__).resolve().parents[1]
REV = ROOT / "resultados_topicos/revisao_metodologica"
OUT = ROOT / "resultados_topicos/exploracao_visual"
ANO_MIN, ANO_MAX = 1970, 2026
ANOS = list(range(ANO_MIN, ANO_MAX + 1))
DEC = [1970, 1980, 1990, 2000, 2010, 2020]


def ler(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def medias_anuais(contagem, totais):
    ponto = [contagem[y] / totais[y] if totais[y] else None for y in ANOS]
    media = []
    for i, y in enumerate(ANOS):
        faixa = ANOS[max(0, i-4):i+1]
        n = sum(totais[a] for a in faixa)
        media.append(sum(contagem[a] for a in faixa) / n if i >= 4 and n else None)
    return ponto, media


def ponto(p):
    return [float(p["x"]), float(p["y"])]


def main():
    leitura = json.loads((OUT / "dados_visuais.json").read_text(encoding="utf-8"))
    registros, atribuicoes = dados()
    totais = Counter(r["ano"] for r in registros)
    volume = defaultdict(Counter)
    artistas = defaultdict(set)
    qtd_letras = defaultdict(set)
    por_grupo = defaultdict(list)
    por_fonte = {"Consolidada": Counter(), "MusicBrainz": Counter(), "Kaggle": Counter()}
    marcadores = {k: re.compile(v) for k, v in MARCADORES.items()}
    triagem_grupo = defaultdict(Counter)
    cruzamento = defaultdict(Counter)
    anchoring = {}
    for r in registros:
        id = r["musica_id"]
        faixa = r["ano"] // 10 * 10
        fonte = "MusicBrainz" if r["fonte_ano"].startswith("musicbrainz") else "Kaggle"
        por_fonte[fonte][faixa] += 1
        por_fonte["Consolidada"][faixa] += 1
        artistas[faixa].add(r["artista"])
        qtd_letras[faixa].add(r["letra"])
        texto = normalizar(r["letra"])
        tI, tE = (atribuicoes[m][id] for m in ("integral", "exploratorio"))
        cruzamento[tI][tE] += 1
        for cat, marcador in marcadores.items():
            if marcador.search(texto):
                triagem_grupo[cat, "integral"][tI] += 1
                triagem_grupo[cat, "exploratorio"][tE] += 1
        for modo, atrib in atribuicoes.items():
            t = str(atrib[id])
            volume[modo, t][r["ano"]] += 1
            por_grupo[modo,t].append(r)
        if normalizar(r['titulo']) in ('sozinhos','diario de um detento (ao vivo)', 'mulheres de atenas','construcao'):
            anchoring[r['titulo']] = [tI, tE, r['ano']]
    assert len(registros) == 34_528 and [sum(totais[y] for y in ANOS if y // 10 * 10 == a) for a in DEC] == [3138,3604,4736,9343,9121,4586]
    assert len({r["letra"] for r in registros}) == 29376

    rng = Random(84051)
    painels = {}
    for modo, info in leitura.items():
        pontos = info["pontos"]
        ids = list(info["quadros"])
        mapBase = {t: [ponto(p) for p in pontos if p["topico"] == t] for t in {*ids, "-2"}}
        fundos = {t: rng.sample(g, min(26, len(g))) for t, g in mapBase.items() if g}
        fundos["-1"] = rng.sample(mapBase["-1"], min(120, len(mapBase["-1"])))
        outros = {}
        for t, g in fundos.items():
            outros[t] = g
        allx, ally = zip(*(ponto(p) for p in pontos), strict=True)
        bounds = [min(allx), max(allx), min(ally), max(ally)]
        grp = {}
        for t, g in info["quadros"].items():
            atual = por_grupo[modo,t]
            artistas_do_grupo = Counter(r["nome_artista"] for r in atual)
            contagem = volume[modo,t]
            tot = len(atual)
            assert tot == sum(r[2] for r in g["serie"])
            artist, artista_n = artistas_do_grupo.most_common(1)[0]
            anual, movel = medias_anuais(contagem, totais)
            ponto_chave = max(g["serie"], key=lambda r:r[1])
            grupo = {
                **g, "n": tot, "artistas":len({r["artista"] for r in atual}), "textos":len({r["letra"] for r in atual}),
                "principal": [artist, artista_n], "anual": anual, "movel": movel,
                "pico": ponto_chave, "mapa": mapBase[t],
                "topArtistasFaixa": {str(d):Counter(r["nome_artista"] for r in atual if r["ano"] // 10 * 10 == d).most_common(4)
                                       for d in (1970, 2020)},
            }
            grp[t] = grupo
        painels[modo] = {"nome": info["nome"], "grupos": grp, "fundo": outros, "bounds": bounds, "pontos": len(pontos)}

    r = ler(OUT / "triagem_por_decada.csv")
    rev = ler(OUT / "leitura_triagem.csv")
    triagem = {}
    for cada in marcadores:
        series = {fonte:[(int(o['periodo'][:4]),int(o['sinalizados']),int(o['registros']))
                         for o in r if o['fonte']==fonte and o['categoria']==cada] for fonte in por_fonte}
        leitura_contagens = {str(faixa):dict(Counter(x["decisao"] for x in rev if x['decada']==str(faixa) and x['categoria']==cada))
                              for faixa in (1970, 2020)}
        assert sum(row[1] for row in series['Consolidada']) == sum(triagem_grupo[cada,"integral"].values())
        triagem[cada] = {"series":series,"revisao":leitura_contagens,
                         "atribuicoes":{m:triagem_grupo[cada,m] for m in atribuicoes}}
    dataset = {
        "rodadas":painels,"anos":ANOS,"decadas":DEC,"volume":[por_fonte['Consolidada'][d] for d in DEC],
        "musicbrainz":[por_fonte['MusicBrainz'][d] for d in DEC], "kaggle":[por_fonte['Kaggle'][d] for d in DEC],
        "artistas":[len(artistas[d]) for d in DEC], "textos":[len(qtd_letras[d]) for d in DEC],
        "totais_ano":totais,"transicao":cruzamento,"triagem":triagem,
    }
    (ROOT / "scripts_visuais/dados_deck_120.json").write_text(json.dumps(dataset,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print(f"{len(registros)} registros, {sum(len(m['grupos']) for m in painels.values())} vistas no atlas")
    for m in ['5','4']:
        print(m, painels['exploratorio']['grupos'][m]['topArtistasFaixa'])
    print('Marcadores',[(c,t['atribuicoes']['integral']) for c,t in triagem.items()])


if __name__ == "__main__":
    main()
