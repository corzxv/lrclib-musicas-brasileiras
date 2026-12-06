"""Extrai tópicos da amostra de letras e seleciona exemplos para revisão."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
from random import Random

from auditar_base import LABELS
from preparar_corpus_topicos import ROOT, SAIDA, SEMENTE


MODELO_EMBEDDINGS = "intfloat/multilingual-e5-small"
REVISAO_EMBEDDINGS = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


def carregar_amostra(caminho):
    with gzip.open(caminho, "rt", encoding="utf-8") as arquivo:
        amostra = [registro for linha in arquivo if (registro := json.loads(linha))["descoberta"]]
    identificadores = {r["musica_id_lrclib"] for r in amostra}
    textos = {r["letra"] for r in amostra}
    if not amostra or len(identificadores) != len(amostra) or len(textos) != len(amostra):
        raise ValueError("A amostra precisa conter letras e identificadores únicos.")
    return amostra


def sortear_por_periodo(amostra, quantidade):
    rng = Random(SEMENTE)
    recorte = []
    for periodo in LABELS:
        candidatos = [r for r in amostra if r["periodo"] == periodo]
        if len(candidatos) < quantidade:
            raise ValueError(f"{periodo} tem apenas {len(candidatos)} letras na amostra")
        recorte.extend(rng.sample(candidatos, quantidade))
    return recorte


def gerar_embeddings(letras, encoder, batch_size=16, progresso=True):
    import numpy as np

    prefixo = "query: "
    tokenizador = encoder.tokenizer
    reserva = len(tokenizador.encode(prefixo, add_special_tokens=True)) + 4
    limite = encoder.max_seq_length - reserva
    blocos, origens, pesos = [], [], []
    for indice, letra in enumerate(letras):
        tokens = tokenizador.encode(letra, add_special_tokens=False, verbose=False)
        if len(tokens) <= limite:
            blocos.append(prefixo + letra)
            origens.append(indice)
            pesos.append(max(len(tokens), 1))
            continue
        for inicio in range(0, len(tokens), limite):
            trecho = tokens[inicio:inicio + limite]
            blocos.append(prefixo + tokenizador.decode(trecho, skip_special_tokens=True))
            origens.append(indice)
            pesos.append(len(trecho))

    vetores = encoder.encode(blocos, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=progresso)
    vetores = vetores.astype(np.float32, copy=False)
    embeddings = np.zeros((len(letras), vetores.shape[1]), dtype=vetores.dtype)
    np.add.at(embeddings, origens, vetores * np.asarray(pesos, dtype=vetores.dtype)[:, None])
    return embeddings / np.maximum(np.linalg.norm(embeddings, axis=1, keepdims=True), 1e-12)


def carregar_encoder(pasta_modelos):
    from sentence_transformers import SentenceTransformer
    import torch

    if not torch.cuda.is_available():
        torch.set_num_threads(8)
    modelo_local = pasta_modelos / "multilingual-e5-small"
    if (modelo_local / "model.safetensors").is_file():
        return SentenceTransformer(str(modelo_local.resolve()))
    return SentenceTransformer(MODELO_EMBEDDINGS, revision=REVISAO_EMBEDDINGS, cache_folder=str(pasta_modelos))


def ajustar_bertopic(letras, embeddings, min_cluster_size=None, prever=True):
    from bertopic import BERTopic
    from hdbscan import HDBSCAN
    from sklearn.feature_extraction.text import CountVectorizer
    from threadpoolctl import threadpool_limits
    from umap import UMAP

    from analisar_temas import STOPWORDS

    modelo = BERTopic(
        language="multilingual",
        umap_model=UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                        random_state=SEMENTE, n_jobs=1),
        hdbscan_model=HDBSCAN(min_cluster_size=min_cluster_size or max(12, len(letras) // 90),
                               min_samples=5, prediction_data=prever, core_dist_n_jobs=1),
        vectorizer_model=CountVectorizer(
            stop_words=STOPWORDS, ngram_range=(1, 2), token_pattern=r"(?u)\b[^\W\d_]{2,}\b",
        ),
        top_n_words=10,
    )
    with threadpool_limits(limits=4):
        topicos, _ = modelo.fit_transform(letras, embeddings=embeddings)
    return modelo, topicos


def descobrir(amostra, pasta_modelos):
    encoder = carregar_encoder(pasta_modelos)
    letras = [r["letra"] for r in amostra]
    return ajustar_bertopic(letras, gerar_embeddings(letras, encoder))


def exportar_resultados(amostra, modelo, topicos, destino):
    destino.mkdir(parents=True, exist_ok=True)
    por_topico = defaultdict(list)
    for registro, topico in zip(amostra, topicos, strict=True):
        por_topico[topico].append(registro)

    rng = Random(SEMENTE)
    with (
        (destino / "topicos.csv").open("w", encoding="utf-8-sig", newline="") as arquivo_topicos,
        (destino / "exemplos_topicos.csv").open("w", encoding="utf-8-sig", newline="") as arquivo_exemplos,
    ):
        tabela = csv.writer(arquivo_topicos, delimiter=";")
        exemplos = csv.writer(arquivo_exemplos, delimiter=";")
        tabela.writerow(["topico", "letras", "pct_amostra", "artistas", "pct_artista_mais_frequente", "termos"])
        exemplos.writerow(["topico", "exemplo", "musica_id_lrclib"])
        for topico in sorted(por_topico, key=lambda valor: (valor == -1, -len(por_topico[valor]), valor)):
            registros = por_topico[topico]
            artistas = Counter(r["artista_ref"] for r in registros)
            termos = [termo for termo, _ in modelo.get_topic(topico)] if topico != -1 else []
            tabela.writerow([topico, len(registros), round(100 * len(registros) / len(amostra), 2),
                             len(artistas), round(100 * max(artistas.values()) / len(registros), 2),
                             " | ".join(termos)])
            por_letra = {r["letra"]: r["musica_id_lrclib"] for r in registros}
            representativas = [] if topico == -1 else (modelo.get_representative_docs(topico) or [])
            ids_centrais = {por_letra[letra] for letra in representativas if letra in por_letra}
            ids_restantes = sorted(set(por_letra.values()) - ids_centrais)
            sorteadas = rng.sample(ids_restantes, min(5, len(ids_restantes)))
            exemplos.writerows([topico, "representativo", ident] for ident in sorted(ids_centrais))
            exemplos.writerows([topico, "sorteado", ident] for ident in sorteadas)

    print(f"{len(por_topico) - (-1 in por_topico)} tópicos | {len(por_topico.get(-1, []))} letras sem tópico")
    print(destino)


def mostrar_exemplos(amostra, caminho, topico):
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        exemplos = [r for r in csv.DictReader(arquivo, delimiter=";") if int(r["topico"]) == topico]
    if not exemplos:
        raise ValueError(f"Tópico {topico} sem exemplos no arquivo {caminho}.")
    letras = {r["musica_id_lrclib"]: r["letra"] for r in amostra}
    for exemplo in exemplos:
        ident = exemplo["musica_id_lrclib"]
        print(f"\n--- {exemplo['exemplo']} | ID {ident} ---\n{letras[ident]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=SAIDA)
    parser.add_argument("--saida", type=Path)
    parser.add_argument("--modelos", type=Path, default=ROOT / "modelos")
    parser.add_argument("--por-periodo", type=int, help="Limita a quantidade de letras por período no piloto.")
    parser.add_argument("--sem-repeticoes", action="store_true",
                        help="Mantém só a primeira ocorrência de cada verso idêntico na letra.")
    parser.add_argument("--ver-topico", type=int, help="Exibe as letras selecionadas para revisão.")
    args = parser.parse_args()
    if args.por_periodo is not None and args.por_periodo < 12:
        parser.error("--por-periodo precisa ser de pelo menos 12 letras")
    destino = args.saida or (SAIDA.parent / "sem_repeticoes" if args.sem_repeticoes else SAIDA.parent)
    amostra = carregar_amostra(args.corpus)
    if args.ver_topico is not None:
        mostrar_exemplos(amostra, destino / "exemplos_topicos.csv", args.ver_topico)
        return
    if args.por_periodo is not None:
        try:
            amostra = sortear_por_periodo(amostra, args.por_periodo)
        except ValueError as erro:
            parser.error(str(erro))
    if args.sem_repeticoes:
        amostra = [dict(r, letra="\n".join(dict.fromkeys(r["letra"].splitlines()))) for r in amostra]
    modelo, topicos = descobrir(amostra, args.modelos)
    exportar_resultados(amostra, modelo, topicos, destino)


if __name__ == "__main__":
    main()
