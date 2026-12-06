import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auditar_reatribuicao_topicos import ler_csv
from revisar_topicos import BASE_COMPLETA, CORPUS, ROOT, SAIDA, SEMENTE, carregar_dados, gravar_csv, limpar_assinaturas, trecho_central, vetores


PASTA = ROOT / "resultados_topicos" / "exploracao_visual"
MODELOS = {"integral": "integral_revisado", "exploratorio": "umap_loreane"}
MARCADORES = {
    "Criminalidade": r"\b(?:trafico de drogas|traficantes?|assalt(?:o|os|ante|antes|aram|ou)|sequestr(?:o|os|ador|adores|ou|aram)|latrocinio|fac[cç](?:ao|oes) criminosa[s]?|furt(?:o|os|aram|ou)|rebeliao no presidio|massacre do carandiru|presidiari[oa]s?|penitenciaria[s]?)\b",
    "Violência": r"\b(?:assassin(?:ato|atos|ou|aram|ad[oa]s?)|homicidios?|tiroteios?|chacinas?|esfaque(?:ou|ado|ada|aram)|espanc(?:ou|aram|ado|ada|amento)|estupros?|estupr(?:ou|aram|ad[oa]s?)|feminicidios?|agressao fisica|tiro[s]? de (?:fuzil|pistola|revolver)|(?:levou|tomou|deu|disparou) (?:um |dois |tres |varios )?tiros?|bala perdida|matou (?:a mulher|o marido|a esposa|a ex|o filho|a filha|o pai|a mae|o irmao|a irma))\b",
    "Conteúdo sexual": r"\b(?:fazer amor|fizemos amor|fez amor|transar|transamos|transou|transando|sexo (?:oral|anal|casual|selvagem)|fazer sexo|fazendo sexo|fizemos sexo|penetracao|orgia[s]?|orgasmo[s]?|masturba(?:cao|r|ndo)|sexual(?:mente)? excitad[oa]s?|cama (?:e|pra) (?:transar|fazer amor))\b",
}


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(c for c in texto if not unicodedata.combining(c))


def dados():
    registros = carregar_dados(CORPUS, BASE_COMPLETA)
    conclusoes = {}
    for modelo, pasta in MODELOS.items():
        conclusoes[modelo] = {r["musica_id"]: int(r["topico"]) for r in ler_csv(SAIDA / pasta / "atribuicoes.csv")}
        if {r["musica_id"] for r in registros} != conclusoes[modelo].keys():
            raise ValueError(f"O recorte não coincide com o ajuste {modelo}.")
    return registros, conclusoes


def mapear(registros, atribuicoes, modelo):
    from umap import UMAP
    from threadpoolctl import threadpool_limits

    if modelo == "integral":
        por_texto = {r["letra"]: r for r in reversed(registros)}
        textos = list(por_texto)
        matriz = None
    else:
        por_texto = {}
        for r in registros:
            por_texto.setdefault(limpar_assinaturas(r), r)
        textos = list(por_texto)
        matriz = vetores([trecho_central(t) for t in textos], ROOT / ".tmp" / "revisao_topicos_cache", ROOT / "modelos", 48)
    grupos = defaultdict(list)
    for i, r in enumerate(por_texto.values()):
        grupos[atribuicoes[r["musica_id"]]].append(i)
    rng = Random(SEMENTE)
    maximos = {-1: 300, -2: 24, 0: 160}
    indices = sorted(i for t, itens in sorted(grupos.items()) for i in rng.sample(itens, min(len(itens), maximos.get(t, 80))))
    if matriz is None:
        matriz = vetores([textos[i] for i in indices], ROOT / ".tmp" / "mapa_integral_cache", ROOT / "modelos", 24)
    else:
        matriz = matriz[indices]
    with threadpool_limits(limits=4):
        coord = UMAP(n_neighbors=25, n_components=2, min_dist=.15, metric="cosine", random_state=SEMENTE, n_jobs=1).fit_transform(matriz)
    linhas = []
    for i, (x, y) in zip(indices, coord, strict=True):
        r = por_texto[textos[i]]
        linhas.append({"x": round(float(x), 4), "y": round(float(y), 4), "topico": atribuicoes[r["musica_id"]],
                       "musica_id": r["musica_id"], "titulo": r["titulo"], "artista": r["nome_artista"], "ano": r["ano"]})
    gravar_csv(PASTA / f"mapa_{modelo}.csv", list(linhas[0]), linhas)


def triagem(registros):
    regexes = {nome: re.compile(expressao) for nome, expressao in MARCADORES.items()}
    denominadores = Counter()
    por_decada = defaultdict(Counter)
    candidatos = defaultdict(list)
    origem = {"musicbrainz_lancamento_gravacao": "MusicBrainz", "kaggle_ano_informado": "Kaggle"}
    for r in registros:
        decada = r["ano"] // 10 * 10
        fonte = origem[r["fonte_ano"]]
        texto = normalizar(r["letra"])
        for f in ("Consolidada", fonte):
            denominadores[decada, f] += 1
        for categoria, regex in regexes.items():
            trechos = set(regex.findall(texto))
            if not trechos:
                continue
            for f in ("Consolidada", fonte):
                por_decada[decada, f][categoria] += 1
            candidatos[categoria, decada].append((r, sorted(trechos)))
    linhas = [{"periodo": f"{inicio}–{min(inicio + 9, 2026)}", "fonte": fonte, "categoria": categoria,
               "sinalizados": por_decada[inicio, fonte][categoria], "registros": n,
               "percentual": 100 * por_decada[inicio, fonte][categoria] / n}
              for (inicio, fonte), n in sorted(denominadores.items()) for categoria in MARCADORES]
    gravar_csv(PASTA / "triagem_por_decada.csv", list(linhas[0]), linhas)

    rng = Random(SEMENTE)
    amostra = []
    for (categoria, decada), itens in sorted(candidatos.items()):
        if decada not in (1970, 2020):
            continue
        for r, termos in rng.sample(itens, min(15, len(itens))):
            amostra.append({"categoria": categoria, "decada": decada, "musica_id": r["musica_id"],
                            "titulo": r["titulo"], "artista": r["nome_artista"], "ano": r["ano"],
                            "termos": " | ".join(termos)})
    gravar_csv(PASTA / "amostra_triagem.csv", list(amostra[0]), amostra)
    (PASTA / "regras_triagem.json").write_text(json.dumps(MARCADORES, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("modo", choices=[*MODELOS, "triagem"])
    args = parser.parse_args()
    PASTA.mkdir(parents=True, exist_ok=True)
    registros, conclusoes = dados()
    if args.modo == "triagem":
        triagem(registros)
    else:
        mapear(registros, conclusoes[args.modo], args.modo)


if __name__ == "__main__":
    main()
