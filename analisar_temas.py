"""Descobre perfis de vocabulário e compara sua presença por gênero e período."""

import csv
import gzip
import io
import json
from collections import defaultdict
from zipfile import ZipFile

import numpy as np
import sklearn
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_limits


LABELS = ["2000-2004", "2005-2009", "2010-2014", "2015-2019", "2020-2023"]
GENEROS = ["sertanejo", "samba", "forro"]
CONJUNTOS = ["treino", "validacao", "teste"]
ARQUIVOS = ["manifesto.csv", *(f"{nome}.jsonl.gz" for nome in CONJUNTOS)]
STOPWORDS = sorted(set("""
a à ao aos as às o os um uma uns umas de da das do dos em no na nos nas num numa
e é ou mas que quê qual quais quem quando como onde porque por pra pro para pelo
pela pelos pelas com sem sob sobre até entre eu me mim comigo você vocês tu ti
te contigo ele ela eles elas lhe lhes seu seus sua suas meu meus minha minhas
teu teus tua tuas nosso nossos nossa nossas este estes esta estas esse esses
essa essas aquele aqueles aquela aquelas aquilo isto isso aí ali cá lá aqui
ser sou somos fui foi eram era são ter tem têm tinha tenho temos há houve
estou está estás estão estava estavam tô tá tão tava tavam vou vai vamos vão
sim não nem só já ainda também muito muita mais menos tanto tanta mesmo mesma
todo toda todos todas nada tudo alguém ninguém outro outra outros outras se
ah oh uh eh ô ó ê ai ha la nanana lalala ie iê ye yeah uou uô ohh ôô ôôô
""".split()))


def carregar(arquivo_zip):
    with ZipFile(arquivo_zip) as pacote:
        if any(pacote.namelist().count(nome) != 1 for nome in ARQUIVOS):
            raise ValueError("O ZIP precisa ter o manifesto e os três JSONL.GZ na raiz.")
        with pacote.open("manifesto.csv") as dados, io.TextIOWrapper(dados, encoding="utf-8-sig", newline="") as texto:
            manifesto = list(csv.DictReader(texto, delimiter=";"))
        metadata = {r["musica_id_lrclib"]: r for r in manifesto}
        if len(metadata) != len(manifesto):
            raise ValueError("O manifesto contém IDs repetidos.")
        registros = []
        vistos = set()
        for conjunto in CONJUNTOS:
            with pacote.open(f"{conjunto}.jsonl.gz") as comprimido, gzip.open(comprimido, "rt", encoding="utf-8") as linhas:
                for linha in linhas:
                    dado = json.loads(linha)
                    ident = dado["musica_id_lrclib"]
                    meta = metadata.get(ident)
                    if (meta is None or ident in vistos or dado["periodo"] not in LABELS
                            or dado["periodo"] != meta["periodo"] or meta["conjunto"] != conjunto):
                        raise ValueError(f"Manifesto e conjuntos divergem para o ID {ident}.")
                    registros.append({
                        "letra": dado["letra"], "conjunto": conjunto, "periodo": dado["periodo"],
                        "artista": meta["artista_ref"], "genero": meta["genero_kaggle"],
                        "sinalizado": bool(json.loads(meta["motivos_revisao"])),
                    })
                    vistos.add(ident)
        if vistos != set(metadata):
            raise ValueError("Alguns registros do manifesto ficaram sem letra.")
    return registros


def ajustar_nmf(letras_treino, n_temas, semente):
    tfidf = TfidfVectorizer(
        stop_words=STOPWORDS, min_df=8, max_df=0.35, max_features=10000,
        token_pattern=r"(?u)\b[^\W\d_]{2,}\b", ngram_range=(1, 2),
        sublinear_tf=True, dtype=np.float32,
    )
    nmf = NMF(n_components=n_temas, init="nndsvda", max_iter=400, tol=0.001, random_state=semente)
    with threadpool_limits(limits=2):
        nmf.fit(tfidf.fit_transform(letras_treino))
    return tfidf, nmf


def aprender_temas(registros, n_temas=12, semente=20261123):
    treino = [i for i, r in enumerate(registros) if r["conjunto"] == "treino"]
    letras = [r["letra"] for r in registros]
    tfidf, nmf = ajustar_nmf((letras[i] for i in treino), n_temas, semente)
    with threadpool_limits(limits=2):
        pesos = nmf.transform(tfidf.transform(letras))
    # Corrige a escala das componentes antes de obter proporções em cada letra.
    pesos *= nmf.components_.sum(axis=1)
    totais = pesos.sum(axis=1, keepdims=True)
    np.divide(pesos, totais, out=pesos, where=totais > 0)
    termos = tfidf.get_feature_names_out()
    temas = [
        {"tema": f"T{i:02d}", "termos": termos[np.argsort(-componente, kind="stable")[:10]].tolist()}
        for i, componente in enumerate(nmf.components_, 1)
    ]
    return temas, pesos, {"ajuste": len(treino), "termos": len(termos), "iteracoes_nmf": nmf.n_iter_,
                          "limite_iteracoes_nmf": nmf.max_iter, "sem_peso": int(np.sum(totais == 0))}


def resumir(registros, pesos, temas):
    celulas = defaultdict(lambda: defaultdict(list))
    limpas = defaultdict(lambda: defaultdict(list))
    for i, r in enumerate(registros):
        if pesos[i].sum() == 0:
            continue
        chave = (r["genero"], r["periodo"])
        celulas[chave][r["artista"]].append(i)
        if not r["sinalizado"]:
            limpas[chave][r["artista"]].append(i)

    def medias(mapa):
        return {artista: pesos[indices].mean(axis=0) for artista, indices in mapa.items()}

    series, pares = [], []
    for genero in GENEROS:
        for periodo in LABELS:
            mapa = celulas[genero, periodo]
            indices = [i for bloco in mapa.values() for i in bloco]
            if not indices:
                raise ValueError(f"Sem letras com peso para {genero} em {periodo}.")
            por_artista = np.array(list(medias(mapa).values())).mean(axis=0)
            por_letra = pesos[indices].mean(axis=0)
            for i, tema in enumerate(temas):
                series.append({"genero": genero, "periodo": periodo, "tema": tema["tema"],
                               "letras": len(indices), "artistas": len(mapa),
                               "peso_medio_por_letra_pct": round(float(100*por_letra[i]), 4),
                               "peso_medio_por_artista_pct": round(float(100*por_artista[i]), 4)})
        for nome, origem in [("todos", celulas), ("sem_sinalizacao_auditoria", limpas)]:
            inicio = origem[genero, LABELS[0]]
            fim = origem[genero, LABELS[-1]]
            comuns = sorted(a for a in inicio.keys() & fim.keys() if len(inicio[a]) >= 3 and len(fim[a]) >= 3)
            if not comuns:
                continue
            antes = medias({a: inicio[a] for a in comuns})
            depois = medias({a: fim[a] for a in comuns})
            delta = np.array([depois[a] - antes[a] for a in comuns]).mean(axis=0)
            for i, tema in enumerate(temas):
                pares.append({"genero": genero, "amostra": nome, "tema": tema["tema"],
                              "artistas_pareados": len(comuns),
                              "letras_inicio": sum(len(inicio[a]) for a in comuns),
                              "letras_fim": sum(len(fim[a]) for a in comuns),
                              "diferenca_media_pp": round(float(100*delta[i]), 4)})
    return series, pares


def salvar_temas(saida, registros, temas, pesos, ajuste):
    saida.mkdir(parents=True, exist_ok=True)
    series, pares = resumir(registros, pesos, temas)
    tabelas = {
        "temas.csv": [{**t, "termos": " | ".join(t["termos"])} for t in temas],
        "temas_por_genero_periodo.csv": series,
        "mesmos_artistas_inicio_fim.csv": pares,
    }
    for nome, dados in tabelas.items():
        if dados:
            with (saida / nome).open("w", encoding="utf-8-sig", newline="") as arquivo:
                writer = csv.DictWriter(arquivo, fieldnames=list(dados[0]), delimiter=";")
                writer.writeheader()
                writer.writerows(dados)
    resumo = {"registros": len(registros), "ajuste": ajuste, "temas": temas, "generos": GENEROS,
              "versoes": {"numpy": np.__version__, "scikit-learn": sklearn.__version__}}
    (saida / "resumo_temas.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return series, pares


def grafico_temas(series, temas, caminho):
    import matplotlib.pyplot as plt

    valores = {(r["genero"], r["periodo"], r["tema"]): r["peso_medio_por_artista_pct"] for r in series}
    fig, eixos = plt.subplots(1, 3, figsize=(16, 7.6), sharey=True, layout="constrained")
    maximo = max(valores.values())
    rotulos = [f"{t['tema']}  {' · '.join(t['termos'][:3])}" for t in temas]
    for eixo, genero in zip(eixos, GENEROS):
        painel = [[valores[genero, p, t["tema"]] for p in LABELS] for t in temas]
        mapa = eixo.imshow(painel, aspect="auto", cmap="Blues", vmin=0, vmax=maximo)
        eixo.set_title("Forró" if genero == "forro" else genero.capitalize(), fontsize=13)
        eixo.set_xticks(range(len(LABELS)), LABELS, rotation=42, ha="right")
        eixo.set_yticks(range(len(temas)), rotulos)
        for i, linha in enumerate(painel):
            for j, valor in enumerate(linha):
                eixo.text(j, i, f"{valor:.1f}".replace(".", ","), ha="center", va="center",
                          color="white" if valor > 0.52*maximo else "#1b3548", fontsize=9)
    fig.suptitle("Perfis de vocabulário por gênero e período do cadastro", fontsize=17, fontweight="bold")
    fig.supxlabel("Média dos pesos por artista. A última faixa cobre quatro anos.", fontsize=11)
    fig.colorbar(mapa, ax=eixos, shrink=.85, label="Peso médio do tema (%)")
    fig.savefig(caminho, dpi=160, facecolor="white")
    return fig
