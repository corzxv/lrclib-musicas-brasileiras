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
