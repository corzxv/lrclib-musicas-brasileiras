# Código de referência do estudo de letras

Esta cópia facilita consultar os scripts pelo ChatGPT. Para rodar os scripts e importar suas dependências, use a estrutura de arquivos do ZIP do estudo.

## `revisar_topicos.py`

Prepara as letras e compara configurações de agrupamento.

````python
"""Audita a preparação e compara agrupamentos de letras de 1970 a 2026."""

import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

import numpy as np

from analisar_temas import STOPWORDS
from avaliar_coerencia_topicos import calcular_coerencia, ler_bertopic
from descobrir_topicos import REVISAO_EMBEDDINGS, carregar_encoder, gerar_embeddings
from preparar_corpus_topicos import ROOT, SEMENTE
from preparar_evolucao_topicos import BASE_COMPLETA, CORPUS


COORTE = (1970, 2026)
MASTRUZ = "wd:Q10327219"
ASSINATURA_MASTRUZ = re.compile(r"\b(?:forr[oó]\s+)?mastruz(?:\s+com)?\s+leite\b", re.I)
RUBRICA = re.compile(
    r"^\s*[\[(](?:intro|refr[aã]o|chorus|verso|verse|ponte|bridge|outro|instrumental|solo|plateia|p[uú]blico)"
    r"(?:\s+[0-9]+)?[\])]\s*", re.I,
)
PALAVRA = re.compile(r"[^\W\d_]{2,}", re.UNICODE)
PARADAS = set(STOPWORDS)
SAIDA = ROOT / "resultados_topicos" / "revisao_metodologica"
BASELINE = ROOT / "resultados_topicos" / "colab" / "bertopic_datadas"


def carregar_dados(corpus, base):
    with gzip.open(corpus, "rt", encoding="utf-8") as arquivo:
        registros = [r for linha in arquivo if (r := json.loads(linha))["ano"]
                     and COORTE[0] <= r["ano"] <= COORTE[1]]
    por_id = {r["musica_id"]: r for r in registros}
    with gzip.open(base, "rt", encoding="utf-8") as arquivo:
        for linha in arquivo:
            meta = json.loads(linha)
            registro = por_id.get(meta["musica_id"])
            if registro is not None:
                registro.update(titulo=meta["titulo"], nome_artista=meta["artista_canonico"])
    if len(por_id) != len(registros) or any("nome_artista" not in r or not r["letra"] for r in registros):
        raise ValueError("A base do recorte não se alinha aos metadados ou tem texto vazio.")
    return registros


def palavras(texto):
    return PALAVRA.findall(texto.lower())


def limpar_assinaturas(registro):
    artista = palavras(registro["nome_artista"] or "")
    resultado = []
    for linha in registro["letra"].splitlines():
        linha = RUBRICA.sub("", linha)
        if len(artista) >= 2 and palavras(linha) == artista:
            continue
        if registro["artista"] == MASTRUZ:
            linha = ASSINATURA_MASTRUZ.sub("", linha)
            if palavras(linha) == ["mastruz"]:
                continue
        if palavras(linha):
            resultado.append(linha.strip())
    return "\n".join(resultado) or registro["letra"]


def trecho_central(texto):
    """Seleciona até cinco versos distintos, cobrindo partes diferentes da letra."""
    linhas = list(dict.fromkeys(texto.splitlines()))
    if len(linhas) <= 5:
        return "\n".join(linha[:160] for linha in linhas)
    termos = [set(palavras(linha)) - PARADAS for linha in linhas]
    frequencias = Counter(termo for grupo in termos for termo in grupo)
    notas = [sum(frequencias[termo] for termo in grupo) / max(len(grupo), 1) ** .5 for grupo in termos]
    limites = [i * len(linhas) // 5 for i in range(6)]
    selecao = [max(range(a, b), key=notas.__getitem__) for a, b in zip(limites[:-1], limites[1:], strict=True)]
    return "\n".join(linhas[i][:160] for i in selecao)


def vetores(textos, destino, pasta_modelos, tamanho_lote):
    destino.mkdir(parents=True, exist_ok=True)
    encoder = carregar_encoder(pasta_modelos)
    assinatura_modelo = REVISAO_EMBEDDINGS if not (pasta_modelos / "multilingual-e5-small" / "model.safetensors").is_file() else "local-e5-small"
    lotes = []
    total_lotes = (len(textos) + 499) // 500
    for numero, inicio in enumerate(range(0, len(textos), 500), 1):
        lote = textos[inicio:inicio + 500]
        chave = hashlib.sha256(json.dumps([assinatura_modelo, str(encoder.device), lote], ensure_ascii=False).encode()).hexdigest()
        arquivo = destino / f"{chave}.npy"
        if arquivo.is_file():
            matriz = np.load(arquivo, allow_pickle=False)
        else:
            matriz = gerar_embeddings(lote, encoder, batch_size=tamanho_lote, progresso=False)
            temporario = arquivo.with_suffix(".tmp")
            with temporario.open("wb") as f:
                np.save(f, matriz, allow_pickle=False)
            temporario.replace(arquivo)
        if matriz.shape != (len(lote), encoder.get_sentence_embedding_dimension()) or not np.isfinite(matriz).all():
            raise ValueError(f"Vetores inválidos no lote {numero}.")
        lotes.append(matriz)
        print(f"Vetores {numero}/{total_lotes} · {inicio + len(lote)} de {len(textos)}", flush=True)
    return np.concatenate(lotes)


def amostrar(textos, quantidade):
    if quantidade is None or quantidade >= len(textos):
        return textos
    indices = sorted(Random(SEMENTE).sample(range(len(textos)), quantidade))
    return [textos[i] for i in indices]


def gravar_csv(path, campos, linhas):
    with path.open("w", newline="", encoding="utf-8-sig") as arquivo:
        writer = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
        writer.writeheader()
        writer.writerows(linhas)


def termos_bertopic(textos, matriz, grupos):
    from bertopic import BERTopic
    from bertopic.cluster import BaseCluster
    from bertopic.dimensionality import BaseDimensionalityReduction
    from sklearn.feature_extraction.text import CountVectorizer

    if not np.any(grupos >= 0):
        return grupos, {}
    modelo = BERTopic(
        language="multilingual", umap_model=BaseDimensionalityReduction(), hdbscan_model=BaseCluster(),
        vectorizer_model=CountVectorizer(stop_words=STOPWORDS, ngram_range=(1, 2), token_pattern=PALAVRA.pattern),
        top_n_words=20,
    )
    rotulos, _ = modelo.fit_transform(textos, embeddings=matriz, y=np.asarray(grupos))
    termos = {int(t): [termo for termo, _ in valores] for t, valores in modelo.get_topics().items() if t >= 0}
    return rotulos, termos


def exportar_configuracao(destino, registros, textos, matriz, grupos, termos, reduzido):
    destino.mkdir(parents=True, exist_ok=True)
    indices = {texto: i for i, texto in enumerate(textos)}
    por_topico = defaultdict(list)
    linhas = []
    for r in registros:
        indice = indices.get(r["texto_limpo"])
        if indice is not None:
            t = int(grupos[indice])
            por_topico[t].append(r)
            linhas.append({"musica_id": r["musica_id"], "ano": r["ano"], "artista": r["nome_artista"],
                           "fonte_ano": r["fonte_ano"], "topico": t})
    gravar_csv(destino / "atribuicoes.csv", ["musica_id", "ano", "artista", "fonte_ano", "topico"], linhas)

    tabela = []
    exemplos = []
    rng = Random(SEMENTE)
    for t, itens in sorted(por_topico.items()):
        artistas = Counter(r["artista"] for r in itens)
        principal, frequencia = artistas.most_common(1)[0]
        distintos = {r["texto_limpo"]: r for r in reversed(itens)}
        nomes = {r["artista"]: r["nome_artista"] for r in itens}
        tabela.append({"topico": t, "registros": len(itens), "textos_distintos": len(distintos),
                       "artistas": len(artistas), "maior_artista": nomes[principal],
                       "maior_artista_percentual": 100 * frequencia / len(itens),
                       "registros_mastruz": artistas[MASTRUZ], "termos": " | ".join(termos.get(t, []))})
        representantes = list(distintos.values())
        centrais = []
        if t >= 0:
            vet = matriz[[indices[r["texto_limpo"]] for r in representantes]]
            ordem = np.argsort(-(vet @ vet.mean(axis=0)), kind="stable")
            centrais = [representantes[i] for i in ordem[:3]]
        ids_centrais = {r["musica_id"] for r in centrais}
        sorteaveis = [r for r in representantes if r["musica_id"] not in ids_centrais]
        sorteados = rng.sample(sorteaveis, min(12 if t == -1 else 5, len(sorteaveis)))
        for tipo, grupo in [("central", centrais), ("sorteado", sorteados)]:
            exemplos.extend({"topico": t, "tipo": tipo, "musica_id": r["musica_id"],
                             "titulo": r["titulo"], "artista": r["nome_artista"], "ano": r["ano"]} for r in grupo)
    gravar_csv(destino / "topicos.csv", list(tabela[0]), tabela)
    gravar_csv(destino / "exemplos.csv", ["topico", "tipo", "musica_id", "titulo", "artista", "ano"], exemplos)
    selecao = Random(SEMENTE).sample(range(len(textos)), min(len(textos), 900))
    gravar_csv(destino / "mapa_amostra.csv", ["umap_1", "umap_2", "topico"], [
        {"umap_1": reduzido[i, 0], "umap_2": reduzido[i, 1], "topico": int(grupos[i])} for i in selecao
    ])
    faixas = defaultdict(Counter)
    faixas_por_texto = defaultdict(set)
    faixas_por_fonte = defaultdict(Counter)
    for linha in linhas:
        inicio = linha["ano"] // 10 * 10
        t = linha["topico"]
        faixas[inicio][t] += 1
        faixas_por_fonte[inicio, linha["fonte_ano"]][t] += 1
    for t, itens in por_topico.items():
        for r in itens:
            inicio = r["ano"] // 10 * 10
            faixas_por_texto[inicio, t].add(r["texto_limpo"])
    gravar_csv(destino / "por_decada.csv", ["inicio", "fim", "topico", "registros", "total", "percentual"], [
        {"inicio": inicio, "fim": min(inicio + 9, COORTE[1]), "topico": t, "registros": contagens[t],
         "total": contagens.total(), "percentual": 100 * contagens[t] / contagens.total()}
        for inicio, contagens in sorted(faixas.items()) for t in sorted(por_topico)
    ])
    gravar_csv(destino / "por_decada_fonte.csv", ["inicio", "fonte", "topico", "registros", "total", "percentual"], [
        {"inicio": inicio, "fonte": fonte, "topico": t, "registros": contagens[t], "total": contagens.total(),
         "percentual": 100 * contagens[t] / contagens.total()}
        for (inicio, fonte), contagens in sorted(faixas_por_fonte.items()) for t in sorted(por_topico)
    ])
    totais_textos = Counter()
    for (inicio, _), distintos in faixas_por_texto.items():
        totais_textos[inicio] += len(distintos)
    gravar_csv(destino / "por_decada_textos.csv", ["inicio", "topico", "textos", "total", "percentual"], [
        {"inicio": inicio, "topico": t, "textos": len(faixas_por_texto[inicio, t]), "total": totais_textos[inicio],
         "percentual": 100 * len(faixas_por_texto[inicio, t]) / totais_textos[inicio]}
        for inicio in sorted(faixas)
        for t in sorted(por_topico)
    ])
    frequencias = Counter({t: len(itens) for t, itens in por_topico.items()})
    return {
        "registros": len(linhas), "textos": len(textos), "topicos": len(frequencias) - (-1 in frequencias),
        "ruido": frequencias[-1], "ruido_pct": 100 * frequencias[-1] / len(linhas),
        "maior_grupo_pct": 100 * max((n for t, n in frequencias.items() if t >= 0), default=0) / len(linhas),
        "grupos_com_80_pct_de_um_artista": sum(t["topico"] >= 0 and t["maior_artista_percentual"] >= 80 for t in tabela),
        "grupos_maioria_mastruz": sum(t["topico"] >= 0 and t["registros_mastruz"] > t["registros"] / 2 for t in tabela),
    }


def comparar(registros, textos, matriz, args):
    from hdbscan import HDBSCAN
    from threadpoolctl import threadpool_limits
    from umap import UMAP

    original = {}
    for r in reversed(registros):
        original[r["texto_limpo"]] = trecho_central(r["letra"])
    alterados = [(i, original[t]) for i, t in enumerate(textos) if original[t] != trecho_central(t)]
    matriz_original = matriz.copy()
    if alterados:
        ids, entradas = zip(*alterados, strict=True)
        matriz_original[list(ids)] = vetores(list(entradas), args.cache, args.modelos, args.lote)
    dados = {
        "registros_recorte": len(registros), "preparo_alterou_registros": sum(r["letra"] != r["texto_limpo"] for r in registros),
        "preparo_alterou_registros_mastruz": sum(r["artista"] == MASTRUZ and r["letra"] != r["texto_limpo"] for r in registros),
        "trechos_alterados_no_controle": len(alterados), "configuracoes": {},
    }
    c = dados["configuracoes"]
    modelos = {"referencia_colab": ler_bertopic(BASELINE / "topicos.csv")}
    minimo = 20 if args.amostra is not None else 50
    geometrias = [
        ("original", matriz_original, 15, 0.0, "cosine", [("trechos_originais", minimo, 5, "eom")]),
        ("limpa", matriz, 15, 0.0, "cosine", [("limpeza_mesmas_opcoes", minimo, 5, "eom")]),
        ("loreane", matriz, 30, 0.15, "euclidean", [
            ("umap_loreane", minimo, 5, "eom"),
            ("vizinhanca_menos_exigente", minimo, 3, "eom"),
            ("grupos_menores", max(12, minimo // 2), 5, "eom"),
            ("ramos_mais_especificos", minimo, 5, "leaf"),
        ]),
    ]
    for etapa, vet, vizinhos, distancia, metrica, configuracoes in geometrias:
        print(f"UMAP · {etapa}", flush=True)
        with threadpool_limits(limits=4):
            reduzido = UMAP(n_neighbors=vizinhos, n_components=5, min_dist=distancia, metric=metrica,
                            random_state=SEMENTE, n_jobs=1).fit_transform(vet)
        for nome, tamanho, min_samples, selecao in configuracoes:
            print(f"HDBSCAN e termos · {nome}", flush=True)
            with threadpool_limits(limits=4):
                grupos = HDBSCAN(min_cluster_size=tamanho, min_samples=min_samples, cluster_selection_method=selecao,
                                 core_dist_n_jobs=1).fit_predict(reduzido)
                rotulos, nomes = termos_bertopic(textos, vet, grupos)
                c[nome] = exportar_configuracao(args.saida / nome, registros, textos, vet, rotulos, nomes, reduzido)
            c[nome].update({"min_cluster_size": tamanho, "min_samples": min_samples, "selecao": selecao,
                            "umap_n_neighbors": vizinhos, "umap_min_dist": distancia, "umap_metric": metrica})
            modelos[nome] = nomes
            print(json.dumps(c[nome], ensure_ascii=False), flush=True)
            (args.saida / "comparacao.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    referencia = amostrar(list(dict.fromkeys(r["letra"] for r in registros)), 2500)
    medidas, janelas = calcular_coerencia(modelos, referencia)
    dados.update({"textos_referencia_npmi": len(referencia), "janelas_npmi": janelas, "coerencia": medidas})
    (args.saida / "comparacao.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def testar_trechos(registros, textos, matriz, args):
    from hdbscan import HDBSCAN
    from threadpoolctl import threadpool_limits
    from umap import UMAP

    integral = vetores(textos, args.cache, args.modelos, args.lote)
    estatisticas = {}
    modelos = {}
    for nome, vet in [("texto_integral", integral), ("cinco_trechos", matriz)]:
        with threadpool_limits(limits=4):
            reduzido = UMAP(n_neighbors=30, n_components=5, min_dist=.15, metric="euclidean",
                            random_state=SEMENTE, n_jobs=1).fit_transform(vet)
            grupos = HDBSCAN(min_cluster_size=20, min_samples=5, core_dist_n_jobs=1).fit_predict(reduzido)
            rotulos, termos = termos_bertopic(textos, vet, grupos)
            estatisticas[nome] = exportar_configuracao(args.saida / nome, registros, textos, vet, rotulos, termos, reduzido)
        modelos[nome] = termos
    avaliacao = sorted({r["texto_limpo"] for r in registros} - set(textos))
    medidas, janelas = calcular_coerencia(modelos, amostrar(avaliacao, 2500))
    (args.saida / "validacao_trechos.json").write_text(json.dumps({
        "configuracoes": estatisticas, "coerencia": medidas, "janelas_npmi": janelas,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--base", type=Path, default=BASE_COMPLETA)
    parser.add_argument("--modelos", type=Path, default=ROOT / "modelos")
    parser.add_argument("--saida", type=Path, default=SAIDA)
    parser.add_argument("--cache", type=Path, default=ROOT / ".tmp" / "revisao_topicos_cache")
    parser.add_argument("--amostra", type=int)
    parser.add_argument("--lote", type=int, default=48)
    parser.add_argument("--preparar-vetores", action="store_true")
    parser.add_argument("--validar-trechos", action="store_true",
                        help="Na amostra, compara os trechos com os mesmos textos integrais.")
    args = parser.parse_args()
    if args.amostra is not None and args.amostra < 300:
        parser.error("A análise por amostra exige pelo menos 300 textos.")
    if args.validar_trechos and args.amostra is None:
        parser.error("Indique o tamanho da amostra para comparar as duas entradas.")
    args.saida.mkdir(parents=True, exist_ok=True)
    registros = carregar_dados(args.corpus, args.base)
    for r in registros:
        r["texto_limpo"] = limpar_assinaturas(r)
    textos = amostrar(list(dict.fromkeys(r["texto_limpo"] for r in registros)), args.amostra)
    print(f"Preparados {len(registros)} registros. Serão vetorizados {len(textos)} textos.", flush=True)
    matriz = vetores([trecho_central(t) for t in textos], args.cache, args.modelos, args.lote)
    if args.preparar_vetores:
        return
    if args.validar_trechos:
        testar_trechos(registros, textos, matriz, args)
    else:
        comparar(registros, textos, matriz, args)


if __name__ == "__main__":
    main()
````

## `descobrir_topicos.py`

Configura e usa o encoder E5.

````python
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
````

## `auditar_reatribuicao_topicos.py`

Gera propostas de revisão e aplica as decisões documentadas.

````python
"""Testa propostas lexicais para letras fora dos grupos do BERTopic original."""

import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from revisar_topicos import BASELINE, BASE_COMPLETA, CORPUS, SAIDA, STOPWORDS, carregar_dados, gravar_csv, limpar_assinaturas


ASSUNTOS_CLAROS = (1, 5, 6)
TOPICOS_COMPARADOS = np.array([0, 1, 2, 4, 5, 6])
DESTINO = SAIDA / "reatribuicao_lexical"


def ler_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def coorte(artista):
    return int.from_bytes(hashlib.sha256(artista.encode()).digest()[:4], "big") % 10


def calibrar(topico, melhor, score, margem, rotulos, calibracao):
    propostas = np.flatnonzero((melhor == topico) & calibracao)
    if len(propostas) < 12:
        return None
    notas, diferencas, acertos = score[propostas], margem[propostas], rotulos[propostas] == topico
    melhor_opcao = None
    limites = np.unique(np.quantile(notas, np.arange(0, .96, .05)))
    for minimo in limites:
        for vantagem in (0, .015, .03, .045, .06, .08, .10):
            aceita = (notas >= minimo) & (diferencas >= vantagem)
            n = int(aceita.sum())
            if n >= 12 and acertos[aceita].mean() >= .95:
                opcao = (n, float(acertos[aceita].mean()), float(minimo), vantagem)
                if melhor_opcao is None or opcao > melhor_opcao:
                    melhor_opcao = opcao
    return melhor_opcao


def propor():
    registros = carregar_dados(CORPUS, BASE_COMPLETA)
    with (BASELINE / "atribuicoes.csv").open(encoding="utf-8-sig", newline="") as arquivo:
        existentes = {r["musica_id"]: int(r["topico"]) for r in csv.DictReader(arquivo, delimiter=";")}
    distintos = {}
    for r in registros:
        rotulo = existentes[r["musica_id"]]
        chave = (r["letra"], rotulo)
        if chave not in distintos:
            distintos[chave] = dict(r, alvo=rotulo, texto=limpar_assinaturas(r))
    docs = list(distintos.values())
    rotulos = np.array([r["alvo"] for r in docs])
    partes = np.array([coorte(r["artista"]) for r in docs])
    reconhecidos = np.isin(rotulos, TOPICOS_COMPARADOS)
    treino = reconhecidos & (partes < 6)
    calibracao = reconhecidos & (partes >= 6) & (partes < 8)
    teste = reconhecidos & (partes >= 8)

    tfidf = TfidfVectorizer(stop_words=STOPWORDS, ngram_range=(1, 2), min_df=3, max_features=40_000,
                            sublinear_tf=True, token_pattern=r"(?u)\b[^\W\d_]{2,}\b", dtype=np.float32)
    tfidf.fit(docs[i]["texto"] for i in np.flatnonzero(treino))
    matriz = tfidf.transform(r["texto"] for r in docs)
    centros = normalize(np.vstack([np.asarray(matriz[treino & (rotulos == t)].mean(axis=0))[0]
                                   for t in TOPICOS_COMPARADOS]))
    with threadpool_limits(limits=4):
        proximidades = matriz @ centros.T
    ordenacao = np.argsort(proximidades, axis=1)
    indices = np.arange(len(docs))
    melhor = TOPICOS_COMPARADOS[ordenacao[:, -1]]
    score = proximidades[indices, ordenacao[:, -1]]
    margem = score - proximidades[indices, ordenacao[:, -2]]

    propostas = []
    estatisticas = {}
    for t in ASSUNTOS_CLAROS:
        opcao = calibrar(t, melhor, score, margem, rotulos, calibracao)
        if opcao is None:
            estatisticas[t] = {"calibrado": False, "propostas_distintas": 0}
            continue
        n, precisao, limiar, vantagem = opcao
        criterio = (melhor == t) & (score >= limiar) & (margem >= vantagem)
        n_teste = int((criterio & teste).sum())
        acertos = int((criterio & teste & (rotulos == t)).sum())
        passa = n_teste >= 10 and acertos / n_teste >= .90
        candidatos = np.flatnonzero(criterio & (rotulos == -1)) if passa else []
        estatisticas[t] = {"calibrado": True, "calibracao_n": n, "calibracao_concordancia": precisao,
                          "teste_n": n_teste, "teste_concordantes": acertos, "limiar": limiar,
                          "vantagem": vantagem, "passou_teste": passa, "propostas_distintas": len(candidatos)}
        for i in candidatos:
            r = docs[i]
            propostas.append({"origem": -1, "topico_proposto": t, "musica_id": r["musica_id"],
                              "titulo": r["titulo"], "artista": r["nome_artista"], "ano": r["ano"],
                              "similaridade": float(score[i]), "margem": float(margem[i])})
    propostas.sort(key=lambda r: (r["topico_proposto"], -r["similaridade"], -r["margem"]))
    DESTINO.mkdir(parents=True, exist_ok=True)
    gravar_csv(DESTINO / "propostas.csv", ["origem", "topico_proposto", "musica_id", "titulo", "artista",
                                          "ano", "similaridade", "margem"], propostas)
    (DESTINO / "avaliacao.json").write_text(json.dumps({
        "textos_treino": int(treino.sum()), "textos_calibracao": int(calibracao.sum()),
        "textos_teste": int(teste.sum()), "topicos": estatisticas,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(estatisticas, ensure_ascii=False), flush=True)


def finalizar(caminho):
    propostas = {r["musica_id"]: r for r in ler_csv(DESTINO / "propostas.csv")}
    revisoes = ler_csv(caminho)
    decisoes = {r["musica_id"]: r["decisao"] for r in revisoes}
    if decisoes.keys() != propostas.keys() or len(revisoes) != len(propostas):
        raise ValueError("É necessária uma decisão por proposta lexical, com IDs coincidentes.")
    if set(decisoes.values()) - {"aceita", "mantida_no_ruido"}:
        raise ValueError("Decisões devem ser 'aceita' ou 'mantida_no_ruido'.")

    registros = carregar_dados(CORPUS, BASE_COMPLETA)
    originais = {r["musica_id"]: int(r["topico"]) for r in ler_csv(BASELINE / "atribuicoes.csv")}
    textos = {r["musica_id"]: r["letra"] for r in registros}
    promovidas = {textos[ident]: int(propostas[ident]["topico_proposto"])
                  for ident, decisao in decisoes.items() if decisao == "aceita"}
    linhas = []
    por_faixa = defaultdict(Counter)
    por_fonte = defaultdict(Counter)
    por_texto = defaultdict(set)
    dados_topico = defaultdict(list)
    for r in registros:
        original = originais[r["musica_id"]]
        topico, etapa = original, "agrupamento_integral"
        if original == 3:
            topico, etapa = -2, "revisao_de_transcricao"
        elif original == -1 and r["letra"] in promovidas:
            topico, etapa = promovidas[r["letra"]], "proposta_lexical_com_leitura"
        elif original == -1:
            etapa = "ruido_mantido"
        linhas.append({"musica_id": r["musica_id"], "ano": r["ano"], "artista": r["nome_artista"],
                       "fonte_ano": r["fonte_ano"], "topico_original": original, "topico": topico, "etapa": etapa})
        inicio = r["ano"] // 10 * 10
        por_faixa[inicio][topico] += 1
        por_fonte[inicio, r["fonte_ano"]][topico] += 1
        por_texto[inicio, topico].add(r["letra"])
        dados_topico[topico].append(r)

    saida = SAIDA / "integral_revisado"
    saida.mkdir(parents=True, exist_ok=True)
    gravar_csv(saida / "atribuicoes.csv", list(linhas[0]), linhas)
    topicos = sorted(dados_topico)
    gravar_csv(saida / "topicos.csv", ["topico", "registros", "artistas", "textos_distintos"], [
        {"topico": t, "registros": len(dados_topico[t]), "artistas": len({r["artista"] for r in dados_topico[t]}),
         "textos_distintos": len({r["letra"] for r in dados_topico[t]})} for t in topicos
    ])
    campos = ["inicio", "fim", "topico", "registros", "total", "percentual"]
    gravar_csv(saida / "por_decada.csv", campos, [
        {"inicio": inicio, "fim": min(2026, inicio + 9), "topico": t, "registros": contagens[t],
         "total": contagens.total(), "percentual": 100 * contagens[t] / contagens.total()}
        for inicio, contagens in sorted(por_faixa.items()) for t in topicos
    ])
    gravar_csv(saida / "por_decada_fonte.csv", ["fonte", *campos], [
        {"fonte": fonte, "inicio": inicio, "fim": min(2026, inicio + 9), "topico": t, "registros": contagens[t],
         "total": contagens.total(), "percentual": 100 * contagens[t] / contagens.total()}
        for (inicio, fonte), contagens in sorted(por_fonte.items()) for t in topicos
    ])
    totais_textos = Counter()
    for (inicio, _), distintos in por_texto.items():
        totais_textos[inicio] += len(distintos)
    gravar_csv(saida / "por_decada_textos.csv", ["inicio", "topico", "textos", "total", "percentual"], [
        {"inicio": inicio, "topico": t, "textos": len(por_texto[inicio, t]), "total": totais_textos[inicio],
         "percentual": 100 * len(por_texto[inicio, t]) / totais_textos[inicio]}
        for inicio in sorted(por_faixa) for t in topicos
    ])
    resumo = {"registros": len(linhas), "decisoes": dict(Counter(decisoes.values())),
              "atribuicoes_por_etapa": dict(Counter(r["etapa"] for r in linhas)),
              "registros_por_topico": {t: len(itens) for t, itens in dados_topico.items()}}
    (saida / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisoes", type=Path, help="Aplica somente as propostas confirmadas na leitura.")
    args = parser.parse_args()
    if args.decisoes:
        finalizar(args.decisoes)
    else:
        propor()


if __name__ == "__main__":
    main()
````

## `scripts_visuais/explorar_letras.py`

Gera as coordenadas dos mapas e faz triagem lexical.

````python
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
````

## `scripts_visuais/gerar_exploracao_visual.py`

Gera os gráficos e GIFs a partir dos CSVs.

````python
import csv
import json
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
REV = ROOT / "resultados_topicos/revisao_metodologica"
OUT = ROOT / "resultados_topicos/exploracao_visual"
PASTA_MAPAS = OUT / "mapas"
PASTA_MAPAS.mkdir(exist_ok=True)
ROTULOS = json.loads((ROOT / "scripts_visuais/casos_exploracao.json").read_text(encoding="utf-8"))
MODOS = {"integral": "integral_revisado", "exploratorio": "umap_loreane"}
NOMES_MODO = {"integral": "Análise integral revisada", "exploratorio": "Ensaio com trechos limpos"}
ANOS = [1970, 1980, 1990, 2000, 2010, 2020]
FAIXAS = ["1970–79", "1980–89", "1990–99", "2000–09", "2010–19", "2020–26"]
PAPEL, TINTA, SEC, GRADE = "#F6F5F0", "#193047", "#495C69", "#D9DFE0"
AZUL, VERDE, TIJOLO = "#2D4BBC", "#087976", "#AF502D"


def ler(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def numero(x, casas=0):
    return f"{x:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def pct(x):
    return f"{numero(x,2)}%"


def titulo(fig, secao, manchete, subtitulo):
    fig.text(.071, .940, secao, color=SEC, fontsize=10, weight="bold")
    fig.text(.071, .875, manchete, color=TINTA, fontsize=26, weight="bold")
    fig.text(.071, .819, subtitulo, color=SEC, fontsize=11)


def eixo(ax):
    ax.set_facecolor(PAPEL)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=7, labelcolor=SEC)
    ax.set_axisbelow(True)


def carregar():
    dados = {}
    for modo, pasta in MODOS.items():
        tabela = ler(REV / pasta / "por_decada.csv")
        origens = ler(REV / pasta / "por_decada_fonte.csv")
        textos = ler(REV / pasta / "por_decada_textos.csv")
        pontos = ler(OUT / f"mapa_{modo}.csv")
        quadro = {}
        for codigo, (nome, descricao, exemplos) in ROTULOS[modo].items():
            linhas = [r for r in tabela if r["topico"] == codigo]
            serie = [(int(r["inicio"]), float(r["percentual"]), int(r["registros"]), int(r["total"])) for r in linhas]
            bases = {"MusicBrainz": [], "Por texto distinto": []}
            for r in origens:
                if r["topico"] == codigo and r["fonte"].startswith("musicbrainz"):
                    bases["MusicBrainz"].append((int(r["inicio"]), float(r["percentual"]), int(r["registros"]), int(r["total"])))
            for r in textos:
                if r["topico"] == codigo:
                    bases["Por texto distinto"].append((int(r["inicio"]), float(r["percentual"]), int(r["textos"]), int(r["total"])))
            assert [r[0] for r in serie] == ANOS and sum(r[3] for r in serie) == 34528
            quadro[codigo] = {"nome": nome, "descricao": descricao, "exemplos": exemplos, "serie": serie, "bases": bases}
        dados[modo] = {"nome": NOMES_MODO[modo], "quadros": quadro, "pontos": pontos}
    return dados


def arrumar_frames(figuras, caminho, tempo):
    frames = []
    for fig in figuras:
        with BytesIO() as buffer:
            fig.savefig(buffer, format="png", dpi=90)
            buffer.seek(0)
            with Image.open(buffer) as im:
                frames.append(im.convert("RGB").quantize(colors=128))
        plt.close(fig)
    frames[0].save(caminho, save_all=True, append_images=frames[1:], duration=[tempo] * (len(frames) - 1) + [3300],
                   loop=0, disposal=2, optimize=False)


def figura_mapa(modo, info, grupo):
    pontos = info["pontos"]
    escolhido = info["quadros"][grupo]
    fig, ax = plt.subplots(figsize=(12, 7), facecolor=PAPEL)
    fig.subplots_adjust(left=.097, right=.94, top=.735, bottom=.145)
    qtd = sum(r["topico"] == grupo for r in pontos)
    titulo(fig, "MAPA DOS TÓPICOS  /  1970–2026", escolhido["nome"],
           f"{info['nome']}   ·   {numero(qtd)} letras em destaque na amostra")
    eixo(ax)
    ax.grid(color=GRADE, linewidth=.6)
    for status, cor, marcador, tamanho, alpha in [("contexto", "#84929D", "o", 15, .22),
                                                ("ruído", "#657784", "x", 18, .32),
                                                ("seleção", AZUL if modo == "integral" else VERDE, "o", 30, .82)]:
        subset = [r for r in pontos if ("seleção" if r["topico"] == grupo else "ruído" if r["topico"] == "-1" else "contexto") == status]
        if subset:
            ax.scatter([float(r["x"]) for r in subset], [float(r["y"]) for r in subset],
                       color=cor, marker=marcador, s=tamanho, alpha=alpha, linewidths=.9 if marcador == "x" else 0)
    ax.set_xlabel("UMAP 1", color=SEC)
    ax.set_ylabel("UMAP 2", color=SEC)
    fig.text(.071, .055, "Cada ponto é uma letra distinta da amostra. A projeção em 2D aproxima a semelhança dos vetores E5.",
             color=SEC, fontsize=9.6)
    fig.text(.071, .030, "Pontos em destaque pertencem ao grupo. Marcas cinza em cruz indicam ruído quando outro grupo está em foco.",
             color=SEC, fontsize=9.6)
    return fig


def mapas(dados):
    def figuras():
        for modo, info in dados.items():
            for grupo in info["quadros"]:
                fig = figura_mapa(modo, info, grupo)
                sufixo = "ruido" if grupo == "-1" else f"topico_{grupo}"
                fig.savefig(PASTA_MAPAS / f"{modo}_{sufixo}.png", dpi=130)
                yield fig
    arrumar_frames(figuras(), OUT / "mapas_dos_topicos.gif", 1650)


def casos_tempo(dados):
    grupos = dados["exploratorio"]["quadros"]
    def figuras():
        for i, faixa in enumerate(FAIXAS):
            fig, ax = plt.subplots(figsize=(12, 7), facecolor=PAPEL)
            fig.subplots_adjust(left=.10, right=.94, top=.736, bottom=.155)
            titulo(fig, "EVOLUÇÃO  /  ENSAIO COM TRECHOS", "Dança, festa e imagens da natureza",
                   f"Participação nas letras do recorte    ·    {faixa}    ·    {numero(grupos['5']['serie'][i][3])} registros na faixa")
            eixo(ax)
            ax.grid(axis="y", color=GRADE)
            ax.set_ylim(-.13, 5.45)
            pos = np.arange(len(ANOS))
            ax.set_xticks(pos, FAIXAS)
            ax.set_xlim(-.27, 5.37)
            ax.set_yticks([0, 1, 2, 3, 4, 5], [f"{n}%" for n in range(6)])
            for codigo, cor, marcador, outro in [("5", VERDE, "o", "4"), ("4", AZUL, "s", "5")]:
                serie = [r[1] for r in grupos[codigo]["serie"]]
                ax.plot(pos[:i + 1], serie[:i + 1], color=cor, linewidth=2.8, marker=marcador, markersize=6, label=grupos[codigo]["nome"])
                deslocamento = 15 if serie[i] >= grupos[outro]["serie"][i][1] else -15
                ax.annotate(pct(serie[i]), (i, serie[i]), xytext=(0, deslocamento), textcoords="offset points",
                            color=cor, weight="bold", ha="center", va="center", fontsize=11)
            ax.legend(loc="upper center", frameon=False, ncols=2, fontsize=11, labelcolor=TINTA)
            fig.text(.071, .052, "Ensaio de descoberta com até cinco versos por letra e 78,91% de ruído. O denominador inclui todos os registros da faixa.",
                     color=SEC, fontsize=9.5)
            if i == len(FAIXAS) - 1:
                fig.savefig(OUT / "danca_e_paisagens.png", dpi=150)
            yield fig
    arrumar_frames(figuras(), OUT / "danca_e_paisagens.gif", 1450)


def mudancas(dados):
    itens = [(r["nome"], r["serie"][-1][1] - r["serie"][0][1]) for codigo, r in dados["exploratorio"]["quadros"].items() if codigo != "-1"]
    itens.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(12, 7), facecolor=PAPEL)
    fig.subplots_adjust(left=.29, right=.939, top=.73, bottom=.145)
    titulo(fig, "ENSAIO COM TRECHOS  /  1970–2026", "Cinco grupos sobem e cinco recuam", "Mudança de participação entre 1970–1979 e 2020–2026")
    eixo(ax)
    ax.grid(axis="x", color=GRADE)
    valores = [v for _, v in itens]
    ax.axvline(0, color=SEC, linewidth=.85)
    ax.barh(range(len(itens)), valores, color=[VERDE if v >= 0 else TIJOLO for v in valores], height=.55)
    ax.set_yticks(range(len(itens)), [nome for nome, _ in itens])
    ax.set_xlim(-4.04, 3.87)
    for y, v in enumerate(valores):
        ax.annotate(f"{'+' if v>=0 else '−'}{numero(abs(v),2)}", (v,y), xytext=(6 if v>=0 else -6,0),
                    textcoords="offset points", va="center", ha="left" if v>=0 else "right", color=TINTA, fontsize=10)
    ax.set_xlabel("Pontos percentuais", color=SEC)
    fig.text(.071, .055, "Mostra a diferença entre as duas pontas da série. Os 10 grupos são hipóteses do ensaio, com 78,91% de ruído.", color=SEC, fontsize=9.5)
    fig.savefig(OUT / "mudancas_no_ensaio.png", dpi=150)
    plt.close(fig)


def figura_triagem():
    linhas = ler(OUT / "triagem_por_decada.csv")
    revisoes = ler(OUT / "leitura_triagem.csv")
    fig, eixos = plt.subplots(1, 3, figsize=(13, 6.1), facecolor=PAPEL)
    fig.subplots_adjust(left=.082, right=.965, top=.72, bottom=.24, wspace=.40)
    titulo(fig, "LEITURA DAS LETRAS  /  TRIAGEM", "Criminalidade, violência e conteúdo sexual", "Percentual de registros com expressões selecionadas em cada faixa")
    for ax, cat in zip(eixos, ["Criminalidade", "Violência", "Conteúdo sexual"], strict=True):
        eixo(ax)
        ax.grid(axis="y", color=GRADE)
        ax.set_title(cat, loc="left", fontsize=14, weight="bold", color=TINTA, pad=9)
        for fonte, cor, linestyle in [("Consolidada", AZUL, "-"), ("MusicBrainz", VERDE, "--")]:
            serie = [float(r["percentual"]) for r in linhas if r["fonte"] == fonte and r["categoria"] == cat]
            ax.plot(ANOS, serie, color=cor, linestyle=linestyle, marker="o", markersize=4, lw=2, label=fonte)
        ax.set_xticks([1970, 1990, 2010, 2020], ["1970", "1990", "2010", "2020–26"])
        ax.set_ylim(0)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x,_: numero(x,1)+"%"))
        fracoes = []
        for d in ("1970", "2020"):
            r = [r for r in revisoes if r["categoria"] == cat and r["decada"] == d]
            fracoes.append(f"{sum(x['decisao']=='referencia_contextual' for x in r)}/{len(r)}")
        ax.text(0,-.27, f"Referências identificadas na amostra\n1970–79  {fracoes[0]}    ·    2020–26  {fracoes[1]}", transform=ax.transAxes,
                color=SEC, fontsize=9.5, linespacing=1.5)
    h,l = eixos[0].get_legend_handles_labels()
    fig.legend(h,l,loc="upper right",bbox_to_anchor=(.969,.808),frameon=False,ncols=2,fontsize=9.6,labelcolor=TINTA)
    fig.text(.071, .047, "As curvas medem ocorrências de um vocabulário escolhido. Gírias, metáforas, versões e expressões de outras épocas afetam a busca.", color=SEC, fontsize=9.5)
    fig.savefig(OUT / "triagem_de_assuntos.png", dpi=150)
    plt.close(fig)


def main():
    dados = carregar()
    (OUT / "dados_visuais.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mapas(dados)
    casos_tempo(dados)
    mudancas(dados)
    figura_triagem()


if __name__ == "__main__":
    main()
````

## `scripts_visuais/preparar_deck_120.py`

Reúne as séries e tabelas usadas nos slides.

````python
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
````

## `scripts_visuais/deck_120.mjs`

Monta a expansão da apresentação editável.

````javascript
const C = {bg:"#F6F5F0", paper:"#FEFDF8", ink:"#193047", muted:"#4B5B69", blue:"#2D4BBC", teal:"#087976", clay:"#AF502D", gray:"#7D8D98", pale:"#C8D0D2", grid:"#D9DFE0", white:"#FFFFFF"};
const palette = ["#2D4BBC","#087976","#AD512F","#6F4C8C","#366B84","#B2721B","#837129","#845347","#B1406B","#516342"];
const invis = {style:"solid",fill:"none",width:0};
const grid = {style:"solid",fill:C.grid,width:1};
const axis = {typeface:"Arial",fontSize:"13pt",color:C.muted};
const decades = ["1970–79","1980–89","1990–99","2000–09","2010–19","2020–26"];
const local = "Projeto Redes Neurais · resultados_topicos/revisao_metodologica e resultados_topicos/exploracao_visual";
const design = "Referência metodológica: Brandizzi, L. E. N. JuriDiscovery (2026). Adaptação a letras de músicas.";
const modeName = {integral:"Análise integral", exploratorio:"Ensaio com trechos"};
const fmt = (x,n=0) => x == null ? "—" : x.toLocaleString("pt-BR",{minimumFractionDigits:n,maximumFractionDigits:n});
const pct = (x,n=2) => fmt(x,n)+"%";
const pp = x => (x>0?"+":x<0?"−":"")+fmt(Math.abs(x),2)+" p.p.";
const groupIds = mode => Object.keys(mode.grupos).sort((a,b)=> a==="-1" ? 1 : b==="-1" ? -1 : Number(a)-Number(b));
const colorOf = id => Number(id)<0 ? C.gray : palette[Number(id)%palette.length];
const pos = (left,top,width,height)=>({left,top,width,height});
const volume = x => x.reduce((a,b)=>a+b,0);

function tx(s,name,str,x,y,w,h,size,o={}) {
  const q=s.shapes.add({name,geometry:"textbox",position:pos(x,y,w,h),fill:"none",line:invis});
  q.text=String(str);
  q.text.style={typeface:"Arial",fontSize:size+"pt",color:o.color??C.ink,bold:o.b??false,italic:o.i??false,insets:0,verticalAlignment:"top",alignment:o.a??"left"};
  return q;
}
function box(s,name,x,y,w,h,fill=C.paper) {
  return s.shapes.add({name,geometry:"rect",position:pos(x,y,w,h),fill,line:invis});
}
function base(deck,title,sub,foot,notes=[],sources=[local]) {
  const s=deck.slides.add({width:1280,height:720});
  s.background.fill=C.bg;
  tx(s,"Title",title,66,52,1148,62,title.length>54?29:32,{b:true});
  tx(s,"Subtitle",sub,69,116,1138,51,16,{color:C.muted});
  box(s,"Linha do rodapé",69,654,1140,1,C.grid);
  tx(s,"Rodapé",foot,69,671,1140,32,10,{color:C.muted,i:true});
  s.speakerNotes.text=[
    ...notes.map(n=>({bulletCharacter:"•",runs:[n]})),
    {runs:[]},{runs:[{run:"Fontes",style:{bold:true}}]},
    ...sources.map(n=>({bulletCharacter:"•",runs:[n]}))
  ];
  return s;
}
function metric(s,label,value,detail,x,y,w,c=C.teal) {
  box(s,label,x,y,w,132,C.paper);
  box(s,"Cor · "+label,x,y,4,132,c);
  tx(s,label,label,x+20,y+11,w-38,31,13,{color:C.muted,b:true});
  tx(s,"Valor · "+label,value,x+20,y+40,w-38,53,31,{color:c,b:true});
  tx(s,"Detalhe · "+label,detail,x+20,y+96,w-38,32,12,{color:C.muted});
}
function split(s,items,top=192) {
  const w=items.length===3?355:549;
  items.forEach(([head,body,c=C.teal],i)=>{
    const x=70+i*(w+33);
    box(s,head,x,top,w,374,C.paper);
    box(s,"Cor · "+head,x,top,w,4,c);
    tx(s,head,head,x+22,top+25,w-44,73,22,{b:true,color:c});
    tx(s,"Texto · "+head,body,x+22,top+108,w-44,245,19,{color:C.ink});
  });
}
function side(s,head,body,x=875,y=204,w=326) {
  tx(s,head,head,x,y,w,58,18,{b:true});
  tx(s,"Texto · "+head,body,x,y+61,w,148,16,{color:C.muted});
}
function line(s,series,categories,area,opts={}) {
  const num=opts.format??"0.0%";
  return s.charts.add("line",{
    position:area,categories,hasLegend:series.length>1,legend:{position:"top",overlay:false,textStyle:axis},
    series:series.map(([name,values,col,symbol="circle",width=3])=>({name,values,valuesFormatCode:num,line:{style:"solid",fill:col,width},marker:{symbol,size:symbol==="none"?2:6,fill:col}})),
    lineOptions:{smooth:false},
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{textStyle:axis,line:grid,tickLabelPosition:opts.annual?"none":"low"},
    yAxis:{textStyle:axis,numberFormatCode:num,min:0,max:opts.max,majorGridlines:grid,line:invis}
  });
}
const values = serie => serie.map(r=>r[1]/100);
function hist(s,rows,area,max=undefined,style="0") {
  return s.charts.add("bar",{
    position:area,categories:rows.map(r=>r[0]),hasLegend:false,
    series:[{name:"Quantidade",values:rows.map(r=>r[1]),valuesFormatCode:style,points:rows.map(([,,c],idx)=>({idx,fill:c??C.teal}))}],
    barOptions:{direction:"column",grouping:"clustered",gapWidth:75},
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{textStyle:axis,line:grid,tickLabelPosition:"low"},
    yAxis:{textStyle:axis,numberFormatCode:style,min:0,max,majorGridlines:grid,line:invis},
    dataLabels:{showValue:true,position:"outEnd",numberFormatCode:style,numberFormatSourceLinked:false,textStyle:{...axis,bold:true}}
  });
}
function bars(s,rows,{x=70,y=190,w=1097,dy=48,label=340,format=fmt,max=undefined}={}) {
  const maxv=max??Math.max(...rows.map(r=>r[1]));
  for(const [i,[name,value,c=C.teal]] of rows.entries()){
    const yy=y+i*dy;
    tx(s,name,name,x,yy,label-15,32,14,{b:true});
    box(s,"Escala · "+name,x+label,yy+2,w-label-120,21,C.grid);
    if(value>0) box(s,"Barra · "+name,x+label,yy+2,Math.max(2,(w-label-120)*value/maxv),21,c);
    tx(s,"Valor · "+name,format(value),x+w-108,yy,104,32,14,{b:true,a:"right",color:c});
  }
}
function table(s,headers,rows,{x=70,y=174,widths,dy=43,shade=null}={}) {
  for(const [i,row] of [headers,...rows].entries()){
    let xx=x;
    for(const [j,v] of row.entries()){
      const fill=i===0?C.ink:shade?.(i-1,j)??(i%2===1?C.paper:"#EEEFEB");
      box(s,"Célula "+i+" "+j,xx,y+i*dy,widths[j]-2,dy-2,fill);
      tx(s,"Texto "+i+" "+j,v,xx+11,y+i*dy+(dy<=35?6:10),widths[j]-22,dy-2,dy<=35?12:14,
         {b:i===0||j===0,color:i===0?C.white:C.ink,a:j===0?"left":"center"});
      xx+=widths[j];
    }
  }
}
const mapSeries = (name,points,fill,size) => ({name,xValues:points.map(p=>p[0]),values:points.map(p=>p[1]),marker:{symbol:"circle",size,fill},line:invis});
function dotMap(s,mode,selected,area) {
  const b=mode.bounds;
  const left=Math.floor(b[0]-0.3),right=Math.ceil(b[1]+0.3),bottom=Math.floor(b[2]-0.3),top=Math.ceil(b[3]+0.3);
  const series=selected==null
    ? groupIds(mode).slice().reverse().map(k=>mapSeries(mode.grupos[k].nome,mode.fundo[k],colorOf(k),k==="-1"?3:5))
    : [mapSeries("Outros pontos",Object.entries(mode.fundo).filter(([k])=>k!==selected).flatMap(([,p])=>p),C.pale,3),
       mapSeries(mode.grupos[selected].nome,mode.grupos[selected].mapa,colorOf(selected),selected==="-1"?4:5)];
  s.charts.add("scatter",{
    position:area,series,scatterOptions:{style:"marker"},hasLegend:false,
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{position:"bottom",tickLabelPosition:"low",crossesAt:bottom,min:left,max:right,textStyle:axis,majorGridlines:grid},
    yAxis:{position:"left",tickLabelPosition:"low",crossesAt:left,min:bottom,max:top,textStyle:axis,majorGridlines:grid}
  });
  tx(s,"Eixo do mapa","UMAP 1",area.left+area.width-114,area.top+area.height-2,111,22,11,{color:C.muted,a:"right"});
  tx(s,"Eixo do mapa","UMAP 2",area.left+16,area.top-1,110,22,11,{color:C.muted});
}
function notesAtlas(g,id,kind) {
  const records=g.serie.map(([d,p,n,N],i)=>decades[i]+": "+fmt(n)+"/"+fmt(N)+" ("+pct(p)+")");
  return [
    modeName[kind]+(id==="-1"?" · atribuição HDBSCAN −1.":" · tópico "+id+"."),
    "Em ordem, os seis períodos registraram "+records.join("; ")+".",
    "A taxa mede a participação no catálogo. O ano é de catálogo; gênero musical ficou fora do agrupamento."
  ];
}
function atlas(deck,d,kind,id,view) {
  const mode=d.rodadas[kind],g=mode.grupos[id],c=colorOf(id);
  const [first,last]=[g.serie[0],g.serie.at(-1)];
  const meta=modeName[kind]+" · "+(id==="-1"?"letras sem grupo estável":"grupo "+id);
  const note=notesAtlas(g,id,kind);
  const foot="LRCLIB · "+modeName[kind]+" · 34.528 registros de 1970 a 2026.";
  let s;
  if(view===0){
    s=base(deck,g.nome+" no mapa",meta+" · amostra de letras distintas",foot,[
      ...note,"Uma segunda projeção UMAP, de duas dimensões, foi usada para leitura. O agrupamento usou cinco dimensões.",
      "Os grupos menores foram sobreamostrados para que apareçam. Distâncias no mapa são aproximadas."
    ]);
    dotMap(s,mode,id,pos(67,188,772,406));
    side(s,id==="-1"?"Pontos em destaque":"Letras em destaque",g.descricao,872,193);
    metric(s,"No mapa",fmt(g.mapa.length),"letras distintas da amostra",872,415,323,c);
    tx(s,"Leitura do mapa","Os pontos cinza dão referência de posição.",874,565,319,54,13,{color:C.muted});
  } else if(view===1) {
    s=base(deck,g.nome+" por período",meta+" · participação dentro de cada faixa","O denominador inclui o ruído. A última faixa vai de 2020 a 2026.",[
      ...note,"A linha MusicBrainz usa as mesmas atribuições; restringe os registros ao ano vindo dessa fonte.",
      "A faixa final com ano MusicBrainz contém 1.340 registros, ante 4.586 na análise consolidada."
    ]);
    line(s,[["Consolidada",values(g.serie),c],["Só MusicBrainz",values(g.bases.MusicBrainz),C.blue===c?C.teal:C.blue,"square"]],decades,pos(66,182,770,399));
    metric(s,"1970–1979",pct(first[1]),fmt(first[2])+" de "+fmt(first[3])+" registros",875,189,320,c);
    metric(s,"2020–2026",pct(last[1]),fmt(last[2])+" de "+fmt(last[3])+" registros",875,343,320,c);
    tx(s,"Variação entre pontas",pp(last[1]-first[1]),894,504,296,58,25,{b:true,color:c});
    tx(s,"Faixa de pico","Maior proporção em "+decades[d.decadas.indexOf(g.pico[0])]+".",894,555,290,54,13,{color:C.muted});
  } else if(view===2) {
    s=base(deck,id==="-1"?g.nome+" em exemplos":g.nome+" em letras",meta,foot,[
      ...note,"Os títulos ilustram leituras possíveis e pertencem ao catálogo. A frequência de artistas conta registros."
    ]);
    const ex=g.exemplos.split(" | ");
    const descricao=kind==="integral"&&id==="0"
      ? "Palavras como amor, coração e vida aproximam narrativas que vão de relacionamentos a histórias sobre trabalho."
      : kind==="exploratorio"&&id==="-1"
        ? "Letras sem grupo estável no ensaio com até cinco versos. O ruído é maior nesta rodada e inclui canções reconhecíveis."
        : g.descricao;
    tx(s,"Descrição",descricao,72,181,1124,81,23,{b:true});
    for(const [i,e] of ex.slice(0,2).entries()){
      const [song,...art]=e.split(" · ");
      const x=70+i*567;
      box(s,"Exemplo · "+song,x,285,540,116,C.paper);
      box(s,"Cor · "+song,x,285,540,4,c);
      tx(s,"Canção · "+song,song,x+17,304,504,40,song.length>37?18:21,{b:true,color:c});
      tx(s,"Artista · "+song,art.join(" · "),x+17,355,504,36,15,{color:C.muted});
    }
    metric(s,"Registros",fmt(g.n),"no período inteiro",70,451,350,c);
    metric(s,"Textos distintos",fmt(g.textos),"após normalização de texto",448,451,350,c);
    metric(s,"Artistas",fmt(g.artistas),"no grupo ou no ruído",826,451,350,c);
  } else {
    s=base(deck,g.nome+" ano a ano",meta+" · taxa anual e proporção móvel de cinco anos","Os extremos da série podem ter menos registros. Cada gráfico tem escala própria.",[
      ...note,"A proporção móvel soma os numeradores e denominadores dos cinco anos encerrados no ano do eixo. Começa em 1974.",
      "O cenário de textos distintos conta cada letra normalizada uma vez no catálogo. A década dessa letra segue o registro selecionado."
    ]);
    const finite=g.anual.filter(Number.isFinite);
    line(s,[["Ano",g.anual,C.gray,"none",1.5],["5 anos",g.movel,c,"none",3]],d.anos.map(String),pos(57,194,786,374),{annual:true});
    const ticks=[1970,1980,1990,2000,2010,2020,2026];
    ticks.forEach(a=>tx(s,"Ano "+a,a,122+((a-1970)/56)*702-22,572,44,24,11,{a:"center",color:C.muted}));
    const distinct=g.bases["Por texto distinto"];
    metric(s,"Por texto distinto",pp(distinct.at(-1)[1]-distinct[0][1]),pct(distinct[0][1])+" → "+pct(distinct.at(-1)[1]),876,197,321,c);
    const max=finite.length?Math.max(...finite):0;
    const year=d.anos[g.anual.indexOf(max)];
    side(s,"Maior taxa anual",year+" · "+pct(max*100)+" em "+fmt(d.totais_ano[year])+" registros da base naquele ano.",881,375,310);
  }
  return s;
}

export function makeAtlas({presentation,input}) {
  const list=[];
  let slot=19;
  for(const [kind, mode] of Object.entries(input.data.rodadas)){
    for(const id of groupIds(mode)){
      if(slot>=input.first && slot<=input.last){
        for(let v=0;v<4;v++){
          const slide=atlas(presentation,input.data,kind,id,v);
          list.push([slot+v,slide.id]);
        }
      }
      slot+=4;
    }
  }
  return {list,total:presentation.slides.items.length};
}

function intro(deck,d,i) {
  const I=d.rodadas.integral,E=d.rodadas.exploratorio;
  let s;
  switch(i){
    case 2:
      s=base(deck,"34.528 registros de 1970 a 2026","Quais assuntos aparecem nas letras e como sua participação muda no catálogo?",
        "O ano é o registrado no catálogo. O corpus usa as letras já reunidas no projeto.",
        ["O registro é identificado pelo par artista e título. Gravações diferentes podem trazer a mesma letra.","Nesse recorte há 29.376 textos distintos após limpeza; a base inclui 1.064 artistas."],[local]);
      metric(s,"Registros","34.528","pares de artista e título",72,207,350);
      metric(s,"Textos distintos","29.376","após limpeza e normalização",451,207,350,C.blue);
      metric(s,"Artistas","1.064","no recorte de 1970 a 2026",830,207,350,C.clay);
      tx(s,"Pergunta do estudo","Ler padrões na letra, reconhecer exemplos e acompanhar o tamanho dos grupos em cada período.",73,418,1045,152,27,{b:true});
      break;
    case 3:
      s=base(deck,"A base tem volumes diferentes a cada década","Total de registros por faixa de ano de catálogo","2020–26 cobre sete anos. A comparação principal usa proporções.",["Somar os seis volumes gera os 34.528 registros da análise."]);
      hist(s,decades.map((k,j)=>[k,d.volume[j],j===5?C.clay:C.teal]),pos(70,195,1114,415),11000);
      break;
    case 4:
      s=base(deck,"De onde vêm os anos das músicas","Letras da LRCLIB com anos vindos do MusicBrainz ou do Kaggle",
        "Fonte do ano é metadado. O agrupamento usa somente o texto da letra.",
        ["A coluna MusicBrainz/Kaggle identifica a fonte escolhida para o ano de cada registro.","A análise de sensibilidade mantém os mesmos tópicos e restringe o catálogo a uma fonte de ano."]);
      metric(s,"MusicBrainz",fmt(volume(d.musicbrainz)),"registros com ano dessa fonte",72,184,530,C.teal);
      metric(s,"Kaggle",fmt(volume(d.kaggle)),"registros com ano dessa fonte",640,184,530,C.blue);
      table(s,["Ano da fonte",...decades],[["MusicBrainz",...d.musicbrainz.map(n=>fmt(n))],["Kaggle",...d.kaggle.map(n=>fmt(n))]],{y:372,widths:[246,144,144,144,144,144,144],dy:54});
      break;
    case 5:
      s=base(deck,"A rede neural transforma texto em vetores","O multilingual E5 small gera a representação usada para encontrar vizinhos",
        "Embeddings de um modelo pré-treinado. A descoberta é não supervisionada.",
        ["A rede pré-treinada mapeia a letra, ou segmentos no ensaio, para um vetor de dimensão 384.","Ano, artista e gênero musical não entram como atributos explícitos do modelo."],
        [local,"Wang et al., Multilingual E5 Text Embeddings. https://huggingface.co/intfloat/multilingual-e5-small"]);
      split(s,[["Letra limpa","O preparo reduz marcações e ruídos de transcrição. A letra fornece a entrada."],["Rede E5","Um encoder pré-treinado representa cada entrada com 384 valores.",C.blue],["Vizinhança","A representação ajuda a identificar textos próximos antes do agrupamento.",C.clay]]);
      break;
    case 6:
      s=base(deck,"Como o BERTopic encontra os grupos","A descoberta, a leitura dos grupos e o uso do ano vêm em etapas",
        "Os anos de catálogo entram na análise temporal. Adaptação da dissertação de Loreane Brandizzi.",
        ["UMAP reduz os vetores para cinco dimensões usadas no HDBSCAN. Um segundo mapa em duas dimensões serve à visualização.",
         "HDBSCAN usa densidade e sinaliza pontos −1. c-TF-IDF ajuda a descrever grupos; os nomes vêm da leitura de termos e exemplos."],
        [local,design,"Grootendorst, BERTopic. https://arxiv.org/abs/2203.05794"]);
      split(s,[["UMAP","Reduz as 384 dimensões do vetor para cinco, preservando parte da estrutura de vizinhança."],
        ["HDBSCAN","Identifica regiões densas e mantém um código de ruído nas letras sem associação estável.",C.blue],
        ["c-TF-IDF e leitura","Palavras e expressões ajudam a ler cada grupo. Exemplos orientam o nome temático.",C.clay]]);
      break;
    case 7:
      s=base(deck,"Duas leituras sobre as mesmas letras","A rodada integral dá a visão principal. A rodada com trechos aprofunda a exploração.",
        "As duas rodadas usam os mesmos 34.528 registros de 1970 a 2026.",
        ["As atribuições pertencem a modelos diferentes; o mesmo registro pode cair em posições diferentes.","A rodada em trechos limita a entrada a até cinco partes úteis e tem mais ruído. Os rótulos das duas análises nunca são somados."],
        [local,design]);
      split(s,[["Análise integral","Usa a letra como unidade. A revisão deixou seis grupos interpretados, 12.331 registros no ruído e 80 em revisão de transcrição."],
        ["Ensaio com trechos","Usa até cinco versos distintos por letra na representação. Os dez grupos têm vocabulário mais específico e 27.246 registros ficaram no ruído.",C.blue]]);
      break;
    case 8:
      s=base(deck,"O que cada ponto do mapa representa","Os mapas usam coordenadas UMAP em duas dimensões e mantêm a posição dentro da rodada",
        "A amostra favorece a visibilidade dos grupos pequenos. A participação vem das curvas.",
        ["Projeção de duas dimensões e amostra de textos distintos. Coordenadas podem mudar entre as duas rodadas.","Não se usam contagens visuais de pontos como estimativa de participação."]);
      dotMap(s,E,"5",pos(69,181,763,420));
      side(s,"Um ponto por letra","As letras do grupo em destaque têm cor. Pontos cinza situam os outros grupos e letras em relação a ele.",875,218);
      side(s,"Quando muda a cor","Os mapas do mesmo ensaio preservam as coordenadas. Só muda a seleção em destaque.",875,415);
      break;
    case 9:
      s=base(deck,"Como ler as curvas no tempo","Exemplo real da participação de Dança e festa em duas faixas",
        "A taxa divide os registros no grupo por todos os registros do período, inclusive o ruído.",
        ["O cálculo para 1970–1979 é 31/3.138. Para 2020–2026 é 179/4.586.","A janela de cinco anos agrega numeradores e denominadores. A comparação de pontas usa pontos percentuais."]);
      metric(s,"1970–1979","0,99%","31 de 3.138 registros",72,199,350,C.teal);
      metric(s,"2020–2026","3,90%","179 de 4.586 registros",451,199,350,C.teal);
      metric(s,"Diferença",pp(E.grupos["5"].serie.at(-1)[1]-E.grupos["5"].serie[0][1]),"entre as faixas de ponta",830,199,350,C.teal);
      tx(s,"Como comparar","As faixas têm tamanhos diferentes. A proporção mostra quanto o grupo ocupa em cada catálogo do período.",73,408,1050,135,24,{b:true});
      break;
    case 10:
      s=base(deck,"Por que parte das letras fica no ruído","O HDBSCAN sinaliza letras sem uma associação suficientemente estável à densidade dos grupos",
        "O ruído entra nas contagens, no denominador das taxas e nos mapas.",
        ["A etiqueta −1 não significa que uma letra não tenha assunto. Grupos pequenos, letras com vários temas e limites de densidade podem gerar essa etiqueta.",
         "A análise integral mantém 80 entradas à parte para revisão de transcrição."]);
      split(s,[["12.331 no integral","35,71% dos 34.528 registros. A revisão confirmou 41 reatribuições de casos inicialmente no ruído."],
        ["27.246 no ensaio","78,91% dos mesmos registros. Os grupos do ensaio servem à exploração e pedem cuidado ao generalizar.",C.blue]]);
      break;
    case 11:
    case 12: {
      const kind=i===11?"integral":"exploratorio",model=d.rodadas[kind];
      const ids=groupIds(model).filter(k=>k!=="-1"), rows=ids.map(id=>[model.grupos[id].nome,fmt(model.grupos[id].n),pct(100*model.grupos[id].n/34528)]);
      s=base(deck,i===11?"Os seis grupos da análise integral":"Os dez grupos do ensaio com trechos",
        "Nomes interpretativos, contagem e participação sobre o catálogo inteiro",
        i===11?"Outros 12.331 registros aparecem no ruído e 80 em revisão de transcrição.":"Outros 27.246 registros permanecem no ruído.",
        ["O número do grupo é interno à rodada. Grupos com nomes parecidos podem conter letras diferentes."]);
      table(s,["Grupo","Registros","% dos 34.528"],rows,{y:175,widths:[620,245,245],dy:i===11?56:40});
      break;
    }
    case 13:
    case 14: {
      const kind=i===13?"integral":"exploratorio",model=d.rodadas[kind];
      const ids=groupIds(model).filter(k=>k!=="-1");
      const mid=(r,j)=>{
        if(j===0)return undefined;
        const se=model.grupos[ids[r]].serie;
        const q=se[j-1][1]/Math.max(...se.map(x=>x[1]));
        return q>.89?"#A9D4C8":q>.62?"#C3DFD7":q>.31?"#D9EAE5":"#E9F1EF";
      };
      s=base(deck,i===13?"Participação por década no integral":"Participação por década no ensaio",
        "A cor marca os períodos de maior participação dentro de cada linha",
        "Cada percentual usa todos os registros da faixa. Escala da cor relativa ao maior valor da linha.",
        ["Use os valores escritos para comparar grupos diferentes. As cores mostram o que foi alto para aquele grupo."]);
      table(s,["Grupo",...decades],ids.map(k=>[model.grupos[k].nome,...model.grupos[k].serie.map(r=>pct(r[1]))]),
        {y:177,widths:[336,131,131,131,131,131,131],dy:i===13?54:40,shade:mid});
      break;
    }
    case 15:
      s=base(deck,"O ruído muda de tamanho nas duas rodadas","Participação das letras sem grupo estável em cada faixa","A análise usa a mesma base com duas representações de texto.",["Compare a cobertura de grupos em cada rodada, sem forçar atribuições."]);
      line(s,[["Integral",values(I.grupos["-1"].serie),C.teal],["Ensaio",values(E.grupos["-1"].serie),C.blue,"square"]],decades,pos(67,185,820,420),{max:1,format:"0%"});
      metric(s,"Integral","35,71%","proporção no catálogo inteiro",887,211,300,C.teal);
      metric(s,"Ensaio","78,91%","proporção no catálogo inteiro",887,369,300,C.blue);
      break;
    case 16: {
      const biggest=Object.entries(d.transicao["0"]).sort((a,b)=>b[1]-a[1]).slice(0,7);
      s=base(deck,"O grupo amplo se distribui no ensaio","As mesmas 19.527 letras do grupo afetivo amplo, reclassificadas com a representação de trechos",
        "Sete destinos mais frequentes no ensaio. O grupo de origem é o tópico 0 da análise integral.",
        ["Como há muita dispersão, é prudente evitar chamar o grupo amplo inteiro de amor.","Os sete destinos estão ordenados por contagem."]);
      bars(s,biggest.map(([k,n])=>[E.grupos[k].nome,n,colorOf(k)]),{y:184,dy:60});
      break;
    }
    case 17:
    case 18: {
      const model=i===17?I:E;
      s=base(deck,i===17?"Mapa geral da análise integral":"Mapa geral do ensaio com trechos",
        "As cores mostram os grupos interpretados na amostra de letras distintas",
        "Amostra por grupo. As coordenadas só são comparáveis dentro da mesma rodada.",
        ["Dê atenção à sobreposição na projeção visual. O HDBSCAN agrupou em cinco dimensões."]);
      dotMap(s,model,null,pos(67,188,770,417));
      groupIds(model).forEach((id,j)=>{
        box(s,"Cor · "+id,878,202+j*34,11,11,colorOf(id));
        tx(s,"Grupo · "+id,model.grupos[id].nome,901,197+j*34,297,30,13,{b:id==="-1"});
      });
      break;
    }
    default: throw Error("Posição de abertura desconhecida "+i);
  }
  return s;
}

export function makeIntro({presentation,input}) {
  const list=[];
  for(let i=input.first;i<=input.last;i++) list.push([i,intro(presentation,input.data,i).id]);
  return {list,total:presentation.slides.items.length};
}

const primary = {
  spotify:"Spotify, Uma Década de Spotify no Brasil. https://newsroom.spotify.com/decade-in-brazil-portuguese/",
  alcance:"Spotify, Loud & Clear 2024. https://newsroom.spotify.com/2025-05-28/como-o-spotify-continua-impulsionando-a-industria-musical-brasileira/",
  ifpi:"IFPI, Engaging with Music 2023. https://www.ifpi.org/ifpis-global-study-finds-were-listening-to-more-music-in-more-ways-than-ever/",
  mercado:"Agência Brasil via CNN Brasil, dados da Pró-Música Brasil sobre 2025. https://www.cnnbrasil.com.br/economia/money/mercado/mercado-fonografico-brasileiro-atinge-r-39-bi-de-faturamento-em-2025/",
  mercado23:"Pró-Música Brasil, Mercado Brasileiro de Música 2023. https://pro-musicabr.org.br/wp-content/uploads/2024/03/Mercado-Brasileiro-em-2023.pdf#page=2",
  ibge:"IBGE, Censo Demográfico 2022, Malha de Setores Censitários, tabela 4. https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102138.pdf#page=97",
  religiao:"IBGE, Censo 2022, Religiões, comparação nacional e Distrito Federal. https://agenciadenoticias.ibge.gov.br/media/com_mediaibge/arquivos/3f1708b5d315aca50d5a7d8764469c45.pdf#page=9",
  ipea:"Ipea e FBSP, Atlas da Violência 2026, gráfico 1.1. https://repositorio.ipea.gov.br/server/api/core/bitstreams/6e855a6f-1a5d-494d-90aa-753862e10369/content#page=8",
  iphan:"Iphan, Samba de Roda. https://bcr.iphan.gov.br/bens-culturais/samba-de-roda-do-reconcavo-baiano/",
  chico:"Chico Buarque, Mulheres de Atenas. https://www.chicobuarque.com.br/obra/cancao/155"
};

const footTriagem="Marcadores indicam candidatos à leitura. Cada taxa usa todos os registros da sua faixa.";
function triagemSlide(deck,d,cat) {
  const q=d.triagem[cat], ser=q.series.Consolidada;
  const n=volume(ser.map(r=>r[1]));
  const leitura={
    Criminalidade:["Os termos acionaram 127 letras. A maior parte dos casos revisados na ponta recente pediu descarte ou cautela.","Antes: 3 de 3 com contexto. Depois: 5 de 15."],
    Violência:["Os termos acionaram 130 letras. As taxas das pontas são 0,16% e 0,15%.","Antes: 0 de 5 com contexto. Depois: 6 de 7."],
    "Conteúdo sexual":["Os termos acionaram 500 letras. A direção também aparece no MusicBrainz.","Antes: 5 de 15 com contexto. Depois: 15 de 15."]
  }[cat];
  const s=base(deck,"Onde aparece "+cat.toLocaleLowerCase("pt-BR"),"Taxa por período e distribuição dos marcadores nos grupos da análise integral",
    footTriagem,[
    "Casos sinalizados por período: "+ser.map((r,i)=>decades[i]+" "+fmt(r[1])+"/"+fmt(r[2])).join("; ")+".",
    leitura[0],leitura[1],"A triagem não enumera todas as representações do tema. Uma letra pode aparecer em mais de uma categoria."
  ]);
  const series=["Consolidada","MusicBrainz"].map((f,i)=>[f,q.series[f].map(r=>r[1]/r[2]),i===0?C.teal:C.blue,i===0?"circle":"square"]);
  line(s,series,decades,pos(60,186,672,384));
  const entries=Object.entries(q.atribuicoes.integral).sort((a,b)=>b[1]-a[1]);
  const top=entries.slice(0,2), rest=n-volume(top.map(([,v])=>v));
  tx(s,"Localização","Nos grupos do integral",758,198,430,37,19,{b:true});
  const rows=[...top.map(([id,v])=>[id==="-1"?"Ruído":id==="0"?"Grupo afetivo amplo":d.rodadas.integral.grupos[id].nome,v,colorOf(id)]),["Demais atribuições",rest,C.gray]];
  bars(s,rows,{x:757,y:263,w:440,dy:55,label:206});
  tx(s,"Resumo da revisão",leitura[1],763,460,431,91,17,{b:true,color:C.muted});
  return s;
}

function fechamento(deck,d,i) {
  const I=d.rodadas.integral,E=d.rodadas.exploratorio;
  const dance=E.grupos["5"], water=E.grupos["4"];
  let s;
  switch(i) {
    case 93: {
      s=base(deck,"As duas direções resistem a recortes da base","Dança e festa sobe e Água e paisagens recua em todos os recortes.",
        "Taxas entre 1970–79 e 2020–26. Cada recorte tem seu próprio denominador.",
        ["A base MusicBrainz tem 3.138 registros no início e 1.340 no fim. O recorte por texto distinto tem 2.226 no início e 4.474 no fim.",
         "Essas conferências mantêm as atribuições da rodada exploratória. O controle de janelas iguais compara 1970–76 e 2020–26: 21/2.115 para 179/4.586 em Dança e festa e 89/2.115 para 42/4.586 em Água e paisagens."]);
      const ar=(ser)=>[pct(ser[0][1])+" → "+pct(ser.at(-1)[1]),pp(ser.at(-1)[1]-ser[0][1])];
      table(s,["Recorte","Dança e festa","Variação","Água e paisagens","Variação"],[
        ["Consolidado",...ar(dance.serie),...ar(water.serie)],
        ["Só MusicBrainz",...ar(dance.bases.MusicBrainz),...ar(water.bases.MusicBrainz)],
        ["Por texto distinto",...ar(dance.bases["Por texto distinto"]),...ar(water.bases["Por texto distinto"])],
        ["Janelas de sete anos",...ar([[1970,2100/2115],dance.serie.at(-1)]),...ar([[1970,8900/2115],water.serie.at(-1)])]
      ],{y:193,widths:[251,241,167,247,205],dy:66});
      tx(s,"Períodos de janelas iguais","Janelas de sete anos comparam 1970–1976 e 2020–2026.",74,557,1120,36,13,{color:C.muted});
      break;
    }
    case 94:
    case 95: {
      const g=i===94?dance:water;
      s=base(deck,i===94?"Quem aparece em Dança e festa":"Quem aparece em Água e paisagens",
        "Quatro artistas com mais registros no grupo em cada ponta da série",
        "Os números contam registros agrupados no ensaio. Cada coluna usa a escala do seu período.",
        ["As gravações entram pelo ano de catálogo. As contagens dependem dos artistas presentes no acervo e podem incluir versões.","Empates seguem a ordem das atribuições do corpus."]);
      const ca=i===94?C.teal:C.blue;
      tx(s,"Primeira faixa","1970–1979 · "+fmt(g.serie[0][2])+" registros",72,190,544,42,18,{b:true,color:ca});
      tx(s,"Faixa recente","2020–2026 · "+fmt(g.serie.at(-1)[2])+" registros",643,190,545,42,18,{b:true,color:ca});
      bars(s,g.topArtistasFaixa["1970"].map(r=>[...r,ca]),{x:72,y:261,w:535,dy:64,label:206});
      bars(s,g.topArtistasFaixa["2020"].map(r=>[...r,ca]),{x:643,y:261,w:535,dy:64,label:206});
      break;
    }
    case 96: {
      const g=I.grupos["1"];
      s=base(deck,"Fé e louvor muda de direção conforme a fonte","O grupo sobe no catálogo consolidado e recua entre os registros com ano MusicBrainz",
        "Análise integral revisada. Os filtros preservam a atribuição ao grupo.",
        ["O catálogo consolidado passa de 142/3.138 para 279/4.586. No MusicBrainz passa de 142/3.138 para 17/1.340.",
         "O Censo de 2022 indica que 29,2% dos moradores de 10 anos ou mais no DF declararam religião evangélica. A média nacional era 26,9%, ante 21,7% em 2010.",
         "Identidade religiosa declarada, letra agrupada e escuta são três medidas diferentes."],[local,primary.religiao]);
      line(s,[["Consolidada",values(g.serie),C.teal],["Só MusicBrainz",values(g.bases.MusicBrainz),C.blue,"square"]],decades,pos(64,180,775,418));
      metric(s,"Consolidada","4,53% → 6,08%","1970–79 a 2020–26",859,203,340,C.teal);
      metric(s,"Só MusicBrainz","4,53% → 1,27%","1970–79 a 2020–26",859,367,340,C.blue);
      break;
    }
    case 97: {
      const ids=["0","3","2","6"];
      s=base(deck,"Outras curvas que ajudam a contar a história","Os grupos diferem no assunto, no volume e na intensidade da mudança",
        "Ensaio com trechos. Participação no início e no fim do recorte.",
        ["As demais curvas, inclusive grupos pequenos, estão no atlas. No Samba e roda vale ler o repertório dos registros alcançados pela clusterização."]);
      table(s,["Grupo","1970–79","2020–26","Mudança","Total"],ids.map(id=>{
        const g=E.grupos[id],a=g.serie[0], b=g.serie.at(-1);
        return [g.nome,pct(a[1]),pct(b[1]),pp(b[1]-a[1]),fmt(g.n)];
      }),{y:196,widths:[401,160,160,190,195],dy:65});
      break;
    }
    case 101:
      s=base(deck,"Como investigamos três assuntos específicos","Criminalidade, violência e conteúdo sexual por busca lexical e leitura amostral",
        footTriagem,["Triagem sobre a letra inteira, com padrões definidos por categoria.","Os casos podem ter metáfora, menção incidental, enquadramento contextual ou passar despercebidos.","Houve leitura amostral de 60 casos sinalizados nas duas pontas; sem amostra independente das letras que ficaram de fora."]);
      split(s,[["Buscar expressões","Cada categoria tem termos definidos antes da checagem. Uma letra pode acionar mais de uma categoria."],
        ["Contar por faixa","Divide-se o número de sinalizações pelo total de registros. As atribuições mostram onde os casos caíram no modelo.",C.blue],
        ["Ler o contexto","Classifica-se uma amostra das sinalizações em referência contextual, fora do sentido ou ambígua.",C.clay]]);
      break;
    case 103: return triagemSlide(deck,d,"Criminalidade");
    case 104: return triagemSlide(deck,d,"Violência");
    case 105: return triagemSlide(deck,d,"Conteúdo sexual");
    case 106:
      s=base(deck,"Onde a busca acerta e onde deixa passar","Dois casos do catálogo ajudam a interpretar os limites da triagem",
        "Exemplos verificáveis no corpus. O modelo agrupa pela semelhança entre letras.",
        ["Diário de um Detento, na versão de Seu Jorge, aciona criminalidade e está no grupo amplo da análise integral.",
         "Mulheres de Atenas, nas versões de Chico Buarque e Ney Matogrosso, está no ruído integral e passa sem acionar o marcador de violência."],
        [local,primary.chico]);
      split(s,[["Diário de um Detento","Na versão de Seu Jorge, aciona expressões ligadas à criminalidade. No método integral, entra no grupo amplo; no ensaio, fica no ruído."],
        ["Mulheres de Atenas","A leitura reconhece coerção. A busca de violência deixa a canção passar, e o método integral põe as versões de Chico e Ney no ruído.",C.clay]]);
      break;
    case 107: {
      s=base(deck,"A leitura conferiu 60 sinalizações","Contagem manual de casos na primeira e na última faixa",
        "As frações descrevem a amostra de candidatos. A busca não foi avaliada nas letras sem alerta.",
        ["A leitura mostrada é exploratória e restrita aos casos sinalizados. Controles por época e termos precisariam de uma amostra maior."]);
      const rows=Object.entries(d.triagem).flatMap(([cat,q])=>[1970,2020].map(a=>{
        const r=q.revisao[a];
        return [cat,decades[d.decadas.indexOf(a)],fmt(r.referencia_contextual??0),fmt(r.fora_do_sentido??0),fmt(r.ambiguo??0),fmt(volume(Object.values(r)))];
      }));
      table(s,["Categoria","Faixa","Contextual","Fora do sentido","Ambígua","Total"],rows,{y:178,widths:[302,145,153,210,144,155],dy:56});
      break;
    }
    case 108:
      s=base(deck,"O que fizemos com os casos no ruído","A revisão recuperou 41 letras para Fé e louvor na análise integral",
        "A busca por pistas foi seguida de leitura. Ao fim, 12.331 registros conservaram o código de ruído.",
        ["A revisão recuperou 41 casos do ruído para o tópico 1. Sem evidência textual de pertencimento, a música conservou o código −1.",
         "As 80 entradas em revisão de transcrição são registradas separadamente."]);
      split(s,[["Sinal do modelo","O HDBSCAN indicou letras sem grupo estável. Essa etapa mantém a informação de incerteza."],
        ["Leitura dos candidatos","A equipe conferiu a letra antes de recuperar casos específicos para Fé e louvor.",C.blue],
        ["Resultado da revisão","Quarenta e uma letras mudaram de grupo. As demais sinalizações preservaram sua situação documentada.",C.clay]]);
      break;
    case 109:
      s=base(deck,"O que cada fonte consegue medir","As letras, o mercado musical e os indicadores sociais têm unidades diferentes",
        "A justaposição dá contexto histórico. Qualquer explicação causal exigiria um desenho próprio.",
        ["O corpus pesa cada registro da base. Os dados de escuta pesam uso; as receitas pesam valores monetários. IBGE e Ipea usam população e registros administrativos."]);
      split(s,[["Catálogo de letras","Percentual de registros no grupo ou com um marcador dentro de cada faixa de ano."],
        ["Escuta e indústria","Dados de plataforma descrevem quem foi ouvido naquele ambiente. A receita mede dinheiro do setor.",C.blue],
        ["População e saúde","Censo conta moradores. O Atlas da Violência usa dados de mortalidade e estimativas.",C.clay]]);
      break;
    case 110:
      s=base(deck,"Como o público escuta música","O recorte internacional da IFPI inclui o Brasil entre os mercados pesquisados",
        "IFPI · Engaging with Music 2023 · pesquisa com pessoas conectadas de 16 a 64 anos.",
        ["As médias são internacionais. O Brasil integra os mercados pesquisados; o número de horas não é uma média exclusiva do Brasil."],
        [primary.ifpi]);
      metric(s,"Horas por semana","20,7 h","média internacional de escuta",72,203,350);
      metric(s,"Métodos de escuta","7 ou mais","média por pessoa pesquisada",451,203,350,C.blue);
      metric(s,"Participantes","43 mil+","pesquisa em 26 mercados",830,203,350,C.clay);
      tx(s,"Interpretação","Uma letra presente no nosso catálogo pode ter sido ouvida pouco ou muito. Para medir escuta, a unidade precisa vir de pesquisas com ouvintes ou dados de reprodução.",73,411,1088,152,22,{b:true});
      break;
    case 111:
      s=base(deck,"O mercado de música gravada cresceu em 2025","A Pró-Música Brasil reportou expansão nas receitas em relação a 2024",
        "Pró-Música Brasil, conforme reportagem da Agência Brasil publicada pela CNN Brasil.",
        ["O crescimento de 14,1% é o reportado pela fonte. O recorte é o mercado fonográfico brasileiro, incluindo modalidades de receita além do digital."],
        [primary.mercado]);
      metric(s,"Receita em 2025","R$ 3,958 bi","mercado fonográfico brasileiro",72,205,350);
      metric(s,"Variação anual","+14,1%","em relação a 2024",451,205,350,C.blue);
      metric(s,"Posição mundial","8º lugar","ranking da IFPI em 2025",830,205,350,C.clay);
      tx(s,"Interpretação","A expansão mede o ambiente comercial em que circula parte do repertório recente. A participação dos tópicos é calculada no acervo de letras.",73,410,1088,140,22,{b:true});
      break;
    case 112:
      s=base(deck,"O streaming concentra boa parte da receita","O mercado digital passou a ocupar o centro do setor de música gravada",
        "Pró-Música Brasil · balanço de 2023 e reportagem da Agência Brasil sobre 2025.",
        ["Os dois anos têm indicadores diferentes no slide: participação do streaming em 2023 e receita digital em 2025.",
         "Receita de streaming e participação de um tema textual medem fenômenos distintos."],
        [primary.mercado23,primary.mercado]);
      metric(s,"Streaming em 2023","87,1%","das receitas totais do setor",72,207,350);
      metric(s,"Digital em 2025","R$ 3,4 bi","arrecadação digital divulgada",451,207,350,C.blue);
      metric(s,"Digital em 2025","+13,2%","em comparação com 2024",830,207,350,C.clay);
      tx(s,"Interpretação","A circulação hoje passa fortemente por plataformas. As curvas do estudo dão o mesmo peso a cada registro, independentemente de reprodução.",73,407,1088,140,22,{b:true});
      break;
    case 113:
      s=base(deck,"A música brasileira tem presença no Top 50","O Spotify descreve seu próprio ranking diário no Brasil em 2024",
        "Spotify · relatório Loud & Clear. Alcance de uma plataforma.",
        ["Os 84% se referem ao Top 50 diário do Spotify Brasil em 2024. Os 25 milhões de horas por dia incluem escutas dentro e fora do Brasil."],
        [primary.alcance]);
      metric(s,"Top 50 diário","84%","presença de artistas brasileiros",72,207,532,C.teal);
      metric(s,"Escuta por dia","25 milhões+","de horas de música brasileira",641,207,532,C.blue);
      tx(s,"Interpretação","O ranking ajuda a escolher exemplos de grande circulação. A letra precisa passar pela conferência da sua presença no corpus e da sua atribuição ao grupo.",73,414,1088,141,22,{b:true});
      break;
    case 114:
      s=base(deck,"Um encontro entre o piseiro e o grupo Dança e festa","Um exemplo do catálogo e um indicador de circulação musical",
        "O resultado do tópico é do ensaio. A fonte externa é o ranking do Spotify no Brasil.",
        ["Vai Ter Piseiro, de Deavele Santos, é um exemplo real do grupo 5. O indicador do Spotify envolve outro artista, Os Barões da Pisadinha.",
         "A leitura lado a lado situa o estilo no período; estimar causa exigiria medir a exposição e o repertório comparável."],
        [local,primary.spotify]);
      split(s,[["A letra no corpus","Vai Ter Piseiro, de Deavele Santos, aparece em Dança e festa. É uma das 179 entradas do grupo em 2020–2026."],
        ["A circulação no Spotify","Os Barões da Pisadinha lideraram a lista brasileira de artistas mais escutados na plataforma em 2021.",C.blue]]);
      break;
    case 115: {
      const g=E.grupos["2"];
      s=base(deck,"Samba e roda no catálogo e no patrimônio","A participação no grupo recuou no ensaio. O samba de roda tem reconhecimento patrimonial",
        "O indicador do ensaio acompanha letras agrupadas. O Iphan documenta uma prática cultural.",
        ["O Samba de Roda foi registrado no Livro das Formas de Expressão em 2004. O grupo do nosso ensaio inclui repertório mais amplo."],
        [local,primary.iphan]);
      metric(s,"1970–1979",pct(g.serie[0][1]),fmt(g.serie[0][2])+" de "+fmt(g.serie[0][3])+" registros",72,207,350);
      metric(s,"2020–2026",pct(g.serie.at(-1)[1]),fmt(g.serie.at(-1)[2])+" de "+fmt(g.serie.at(-1)[3])+" registros",451,207,350,C.blue);
      metric(s,"Registro do Iphan","2004","Samba de Roda",830,207,350,C.clay);
      tx(s,"Interpretação","O número ajuda a falar da presença do vocabulário no acervo. A documentação do Iphan descreve a história e a continuidade da prática.",73,414,1088,141,22,{b:true});
      break;
    }
    case 116:
      s=base(deck,"Homicídios no Brasil no Atlas da Violência","Taxas por 100 mil habitantes, entre 2014 e 2024",
        "Ipea e FBSP · Atlas da Violência 2026 · registros da saúde e estimativas.",
        ["Em 2024 a saúde registrou 42.590 homicídios. A taxa estimada inclui parte das mortes violentas antes classificadas como causa indeterminada.",
         "O indicador se restringe à violência letal. A triagem de letras trata referências textuais a um conjunto de situações."],
        [primary.ipea]);
      line(s,[["Registrados",[30.2,29.3,30.8,32.1,28.2,22,23.9,22.8,22.1,21.7,20.1],C.blue],
        ["Estimados",[32,31.1,32.7,33.8,30.7,25.5,26.6,25.3,24.9,23.5,23.4],C.clay,"square"]],
        Array.from({length:11},(_,a)=>String(2014+a)),pos(69,185,805,412),{max:40,format:"0"});
      metric(s,"Registros em 2024","42.590","homicídios",883,200,303,C.blue);
      metric(s,"Taxa estimada","23,4","por 100 mil em 2024",883,359,303,C.clay);
      break;
    case 117:
      s=base(deck,"O Brasil se tornou mais urbano no período","O Censo situa a transformação dos domicílios ao longo da série",
        "IBGE, Censo Demográfico 2022, tabela 4. As categorias e datas seguem os censos.",
        ["Entre 1970 e 2022, a população residente passou de 93.139.037 para 203.080.756 e o grau de urbanização passou de 55,92% a 87,41%.",
         "O Censo é contexto para mudanças de repertório. Seria preciso dado geográfico de produção e escuta para testar um vínculo com o grupo Água e paisagens."],
        [primary.ibge]);
      line(s,[["Grau de urbanização",[.5592,.6759,.7559,.8125,.8436,.8741],C.teal]],
        ["1970","1980","1991","2000","2010","2022"],pos(66,179,785,417),{max:1,format:"0%"});
      metric(s,"Habitantes em 1970","93,1 milhões","55,92% em área urbana",871,205,326,C.teal);
      metric(s,"Habitantes em 2022","203,1 milhões","87,41% em área urbana",871,366,326,C.blue);
      break;
    case 118:
      s=base(deck,"Até onde os paralelos ajudam a explicar","Quatro aproximações entre achados do catálogo e fontes externas",
        "As fontes externas contextualizam o período. As unidades e a cobertura diferem.",
        ["Trate como hipóteses para uma etapa nova. Seriam necessários dados anuais de escuta, origem de artistas ou anotação humana ampla para sustentar explicações."],
        [local,primary.spotify,primary.ibge,primary.ipea,primary.religiao]);
      table(s,["Na letra","Indicador externo","Pergunta para testar"],[
        ["Dança e festa","Piseiro no Spotify","A escuta acompanha o vocabulário?"],
        ["Água e paisagens","Urbanização no Censo","A origem do repertório mudou?"],
        ["Menções a violência","Homicídios no Atlas","Que formas de violência a letra retrata?"],
        ["Fé e louvor","Religião declarada no Censo","Que repertório religioso circula no DF?"]
      ],{y:196,widths:[279,340,502],dy:69});
      break;
    case 119:
      s=base(deck,"O que o estudo permite afirmar","Um panorama de 34.528 registros entre 1970 e 2026",
        "Resultados descritivos do catálogo. As fontes e os denominadores acompanham as figuras.",
        ["O contraste dança e paisagens foi checado no MusicBrainz e por texto distinto. O comportamento de fé muda com a fonte usada.",
         "A busca lexical encontra uma alta de sinalizações sexuais; evidência insuficiente para a evolução temática de criminalidade e violência."],
        [local]);
      split(s,[["Dança e paisagens","A participação de Dança e festa subiu. Água e paisagens recuou. As duas direções persistiram nos recortes alternativos."],
        ["Grupos e ruído","Os grupos resumem padrões de linguagem. A rodada com trechos mostra um atlas mais diverso e deixa mais letras no ruído.",C.blue],
        ["Temas sensíveis","A triagem encontra mais sinais sexuais. Para criminalidade e violência, a leitura disponível é inconclusiva sobre a evolução.",C.clay]]);
      break;
    case 120:
      s=base(deck,"O caminho para a apresentação em sala","Da base de letras aos resultados que o catálogo sustenta",
        "O atlas e as notas mantêm as curvas, exemplos, fontes e verificações para a versão de trabalho.",
        ["Uma fala curta pode se apoiar na abertura e no método, no mapa geral, nas curvas de dança/paisagem, na triagem e no fechamento.",
         "Números e rótulos podem ser verificados nas tabelas do projeto. Use a discussão externa para abrir perguntas."],
        [local,design]);
      split(s,[["Mostrar como foi feito","Apresentar a base, a rede E5 e o mapa. Mostrar onde ficam os temas reconhecidos e onde fica o ruído."],
        ["Contar a mudança","Comparar Dança e festa com Água e paisagens. Usar a lista de cinco altas e cinco quedas para ampliar a leitura.",C.blue],
        ["Voltar aos exemplos","Ouvir o que as letras contam. Interpretar o que passa pela triagem e fechar com o que ainda precisa de evidência.",C.clay]]);
      break;
    default: throw Error("Posição de fechamento desconhecida "+i);
  }
  return s;
}

export function makeClosing({presentation,input}) {
  const list=[];
  for(let i=input.first;i<=input.last;i++){
    if([98,99,100,102].includes(i))continue;
    list.push([i,fechamento(presentation,input.data,i).id]);
  }
  return {list,total:presentation.slides.items.length};
}
````

## `scripts_visuais/letras_slides.mjs`

Monta as figuras e o GIF usados nos primeiros slides de resultados.

````javascript
const C = {bg:"#F6F5F0",ink:"#193047",muted:"#4B5B69",blue:"#2D4BBC",green:"#087976",clay:"#AF502D",gray:"#AAB8BD",grid:"#D9DFE0"};
const frame = (left,top,width,height) => ({left,top,width,height});
const invis = {style:"solid",fill:"none",width:0};
const grid = {style:"solid",fill:C.grid,width:1};
const cat = ["1970–79","1980–89","1990–99","2000–09","2010–19","2020–26"];
const FONT = "Arial";
const axis = {typeface:FONT,fontSize:"12pt",color:C.muted};

function textBox(slide,name,text,x,y,w,h,size,options={}) {
  const s=slide.shapes.add({name,geometry:"textbox",position:frame(x,y,w,h),fill:"none",line:invis});
  s.text=text;
  s.text.style={typeface:FONT,fontSize:`${size}pt`,color:options.color??C.ink,bold:options.bold??false,italic:options.italic??false,insets:0,verticalAlignment:"top",alignment:options.align??"left"};
  return s;
}

function body(deck,title,sub,footer) {
  const slide=deck.slides.add({width:1280,height:720});
  slide.background.fill=C.bg;
  textBox(slide,"Title",title,66,52,1148,61,32,{bold:true});
  textBox(slide,"Subtitle",sub,68,115,1140,46,16,{color:C.muted});
  textBox(slide,"Rodapé",footer,68,673,1140,34,10,{color:C.muted,italic:true});
  return slide;
}

function notas(slide,cues,sources) {
  slide.speakerNotes.text=[
    {runs:[{run:"Notas",style:{bold:true}}]},
    ...cues.map(c=>({bulletCharacter:"•",runs:[c]})),
    {runs:[]},{runs:[]},
    {runs:[{run:"Fontes",style:{bold:true}}]},
    ...sources.map(c=>({bulletCharacter:"•",runs:[c]})),
  ];
}

function tituloApoio(slide,t,x,y,w) {
  textBox(slide,"Panel heading",t,x,y,w,38,19,{bold:true});
}

function frase(slide,n,t,x,y,w,h) {
  textBox(slide,n,t,x,y,w,h,17,{color:C.muted});
}

function line(slide,series,max,pos) {
  return slide.charts.add("line",{
    position:pos,categories:cat,hasLegend:true,legend:{position:"top",overlay:false,textStyle:axis},
    series:series.map(([name,values,color,symbol])=>({name,values,valuesFormatCode:"0.00%",line:{style:"solid",fill:color,width:3},marker:{symbol,size:6,fill:color}})),
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{textStyle:axis,line:grid},
    yAxis:{textStyle:axis,numberFormatCode:"0%",min:0,max,majorUnit:.01,majorGridlines:grid,line:invis},
  });
}

function mapa(slide,groups,foco) {
  const serie=(name,points,color,symbol,size)=>({name,xValues:points.map(p=>p[0]),values:points.map(p=>p[1]),marker:{symbol,size,fill:color},line:invis});
  return slide.charts.add("scatter",{
    position:frame(64,176,732,455),series:[
      serie("Outras letras",groups.outros.concat(groups[foco === "amplo" ? "paz" : "amplo"]),C.gray,"circle",3),
      serie("Ruído",groups.ruido,"#7D8D98","x",4),
      serie("Em destaque",groups[foco],C.blue,"circle",5),
    ],scatterOptions:{style:"marker"},hasLegend:true,legend:{position:"top",overlay:false,textStyle:axis},
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{title:{text:"UMAP 1",textStyle:axis},textStyle:axis,majorGridlines:grid},
    yAxis:{title:{text:"UMAP 2",textStyle:axis},textStyle:axis,majorGridlines:grid},
  });
}

export async function blocoUm({presentation,input}) {
  let s=body(presentation,"Dança e festa ganhou participação no ensaio","O grupo de água e paisagens recuou entre 1970–1979 e 2020–2026",
             "Ensaio com trechos limpos. A base tem 34.528 registros e o ensaio deixou 78,91% no ruído.");
  line(s,[["Dança e festa",input.danca,C.green,"circle"],["Água e paisagens",input.agua,C.blue,"square"]],.05,frame(58,190,752,415));
  tituloApoio(s,"Dança e festa",855,205,350);
  textBox(s,"Pontas da dança","0,99% a 3,90%",855,251,350,61,29,{bold:true,color:C.green});
  frase(s,"Exemplo de dança","Vai Ter Piseiro, de Deavele Santos",855,318,340,66);
  tituloApoio(s,"Água e paisagens",855,417,350);
  textBox(s,"Pontas da paisagem","3,98% a 0,92%",855,462,350,61,29,{bold:true,color:C.blue});
  frase(s,"Exemplo de paisagens","Memória das Águas, na voz de Maria Bethânia",855,527,355,75);
  notas(s,["O denominador de cada ponto inclui o ruído. Os anos de 2020 a 2026 formam uma faixa de sete anos.","As direções também aparecem no MusicBrainz. Na faixa final, dança e festa fica em 2,54% e água e paisagens em 1,72%.","O GIF avulso acompanha os seis períodos e pode abrir a fala sobre as curvas."],["LRCLIB, MusicBrainz e Kaggle. Ensaio UMAP Loreane, por_decada.csv e por_decada_fonte.csv, tópicos 4 e 5."]);

  s=body(presentation,"Cinco grupos sobem e cinco recuam","Variação entre as duas pontas do recorte, em pontos percentuais",
         "Ensaio com trechos limpos. As variações são descritivas e os rótulos vêm da leitura de exemplos.");
  const ranks=input.ranks;
  s.charts.add("bar",{
    position:frame(65,172,1137,470),categories:ranks.map(r=>r[0]),hasLegend:false,
    series:[{name:"Variação (p.p.)",values:ranks.map(r=>r[1]),valuesFormatCode:"+0.00;-0.00;0.00",points:ranks.map((r,idx)=>({idx,fill:r[1]>=0?C.green:C.clay}))}],
    barOptions:{direction:"bar",grouping:"clustered",gapWidth:63},chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{min:-3.6,max:3.6,majorUnit:1,majorGridlines:grid,textStyle:axis},
    yAxis:{tickLabelPosition:"low",textStyle:{...axis,fontSize:"13pt"},line:invis},
    dataLabels:{showValue:true,position:"outEnd",numberFormatCode:"+0.00;-0.00;0.00",numberFormatSourceLinked:false,textStyle:{...axis,bold:true}},
  });
  notas(s,["Ler diferenças em pontos percentuais. O gráfico não compara o tamanho dos temas nem estima a mudança no conjunto da música nacional.","O Samba de Roda é reconhecido pelo Iphan como patrimônio cultural. Essa referência contextualiza o assunto, medido aqui apenas pela participação no catálogo estudado."],["Ensaio UMAP Loreane, por_decada.csv, diferença 2020–26 menos 1970–79.","Iphan, Samba de Roda do Estado da Bahia. https://bcr.iphan.gov.br/bens-culturais/samba-de-roda-do-reconcavo-baiano/"]);
  return {total:presentation.slides.items.length};
}

export async function blocoDois({presentation,input}) {
  let s=body(presentation,"Por que o grupo afetivo é amplo?","O grupo reúne 19.527 registros e mistura histórias com assuntos diferentes",
             "Análise integral revisada. Cada ponto do mapa mostra uma letra distinta da amostra em duas coordenadas UMAP.");
  mapa(s,input.mapa,"amplo");
  tituloApoio(s,"Sozinho",841,225,350);
  frase(s,"Sozinho","Na voz de Caetano Veloso. Dúvida e solidão num relacionamento.",841,271,345,83);
  tituloApoio(s,"Construção",841,386,350);
  frase(s,"Construção","De Chico Buarque. Uma narrativa sobre trabalho e morte na cidade.",841,432,345,90);
  frase(s,"Leitura do grupo","O grupo cresce de 47,74% para 64,00% no catálogo.",841,550,360,70);
  notas(s,["As duas gravações estão no grupo amplo do ajuste integral. Use o contraste entre as histórias para explicar o limite de interpretar o grupo como um indicador de amor.","O mapa é uma projeção feita para leitura, com amostra por grupo. A proporção de pontos na tela depende dessa amostra."],["Atribuições da análise integral revisada, grupo 0. Mapa E5/UMAP calculado com as letras integrais selecionadas.","Discografia oficial de Chico Buarque, Construção. https://www.chicobuarque.com.br/obra/album/12","Ecad, Sozinho na gravação de Caetano Veloso. https://www4.ecad.org.br/noticias/ecad-presenteia-participantes-da-promocao-cd-de-ouro/"]);

  s=body(presentation,"Paz e relações mistura dois repertórios","Os 97 registros incluem canções sobre paz coletiva e sobre vínculos afetivos",
         "Análise integral revisada. O mapa usa a mesma projeção da página anterior, com novo destaque.");
  mapa(s,input.mapa,"paz");
  tituloApoio(s,"A Paz",841,225,350);
  frase(s,"A Paz","Roupa Nova. Versão de Heal the World, com apelo à paz coletiva.",841,271,345,83);
  tituloApoio(s,"Faltando um Pedaço",841,386,376);
  frase(s,"Faltando um Pedaço","Djavan. A letra fala de amor e da dor ligada à relação.",841,432,345,90);
  frase(s,"Leitura do grupo","O recorte tem 9 registros nas duas pontas. A proporção cai de 0,29% para 0,20%.",841,550,368,103);
  notas(s,["O título A Paz também existe na obra de Gilberto Gil, com outra composição. A gravação do Gil está no ruído da rodada integral. Cite a do Roupa Nova como exemplo do grupo.","Versões da mesma obra podem ficar próximas. Cheque os exemplos antes de interpretar a curva como um assunto único."],["Atribuições da análise integral revisada, grupo 4, por_decada.csv.","Djavan, Seduzir. https://djavan.com.br/en/discography/seduzir/","A Paz (Heal the World), gravação com Roupa Nova. https://www.youtube.com/watch?v=Ft3VDIoEa80"]);
  return {total:presentation.slides.items.length};
}

export async function blocoTres({presentation,input}) {
  let s=body(presentation,"A busca encontrou mais referências sexuais","A triagem conta expressões das letras. A leitura de 60 casos mostrou diferenças de sentido",
             "Triagem lexical nos 34.528 registros. As categorias podem se sobrepor. A revisão cobre sinalizados das duas pontas.");
  line(s,[["Conteúdo sexual",input.triagem.sexo,C.green,"circle"],["Criminalidade",input.triagem.crime,C.blue,"square"],["Violência",input.triagem.violencia,C.clay,"diamond"]],.035,frame(58,185,754,422));
  tituloApoio(s,"Conteúdo sexual",846,210,355);
  frase(s,"Expressões sexuais","As ocorrências passam de 0,57% para 2,94%. No MusicBrainz, a última faixa tem 1,49%.",846,259,363,126);
  tituloApoio(s,"Violência e criminalidade",846,411,366);
  frase(s,"Limite da triagem","A busca deixou passar a agressão descrita em Mulheres de Atenas e marcou metáforas de assalto.",846,461,367,150);
  notas(s,["Na leitura dos sinalizados, conteúdo sexual deu 5 de 15 identificáveis nos anos 1970 e 15 de 15 na faixa final. Períodos têm amostras pequenas e podem incluir versões.","Metáforas e gírias mudam por época. A leitura dos sinalizados avalia o contexto desse conjunto e não mede a sensibilidade nos textos que o filtro deixou de sinalizar.","As curvas de criminalidade e violência não sustentam uma generalização sobre os assuntos."],["Triagem lexical por década e leitura de 60 sinalizados, em resultados_topicos/exploracao_visual.","Chico Buarque e Augusto Boal, Mulheres de Atenas. https://www.chicobuarque.com.br/obra/cancao/155"]);

  s=body(presentation,"Os pontos ajudam a conferir cada grupo","O destaque muda por assunto e as outras letras dão contexto ao mapa",
         "Projeções por amostragem. A análise integral e o ensaio com trechos usam mapas distintos.");
  s.images.add({path:input.gif,contentType:"image/gif",fit:"contain",alt:"GIF com os mapas de tópicos e ruído, em sequência",position:frame(66,163,808,474)});
  tituloApoio(s,"O que olhar",913,226,296);
  frase(s,"Foco","Compare uma região concentrada, como a de um repertório comum, com um grupo que aparece espalhado pelo mapa.",913,283,295,176);
  notas(s,["Mostre a alternância entre grupos no GIF. O mapa pode aproximar textos por tema, estilo de transcrição ou repetição de versos.","Os mapas individuais e o GIF também estão disponíveis fora da apresentação."],["Projeções UMAP em 2D a partir dos vetores E5. Mapas estratificados por grupo, arquivo mapas_dos_topicos.gif."]);
  return {total:presentation.slides.items.length};
}
````
