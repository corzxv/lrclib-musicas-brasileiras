"""Aplica um único conjunto de tópicos a toda a base e calcula séries por fonte de data."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
from random import Random
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from threadpoolctl import threadpool_limits

from analisar_temas import ajustar_nmf
from auditar_base import period
from descobrir_topicos import REVISAO_EMBEDDINGS, ajustar_bertopic, carregar_encoder, gerar_embeddings, sortear_por_periodo
from preparar_corpus_topicos import ROOT, SEMENTE


KAGGLE = "Kaggle auditado"
MUSICBRAINZ = "MusicBrainz – lançamento"


def carregar_corpus(caminho):
    with gzip.open(caminho, "rt", encoding="utf-8") as arquivo:
        registros = [json.loads(linha) for linha in arquivo]
    if not registros or len({r["musica_id"] for r in registros}) != len(registros):
        raise ValueError("O corpus deve ter IDs únicos e pelo menos uma letra.")
    candidatos = [
        dict(r, periodo=period(r["ano_kaggle_auditado"]))
        for r in registros if r["descoberta"] and r["letra"]
    ]
    piloto = sortear_por_periodo(candidatos, 100)
    return registros, piloto


def atribuir_nmf(piloto, textos):
    tfidf, modelo = ajustar_nmf(piloto, 12, SEMENTE)
    termos = tfidf.get_feature_names_out()
    nomes = {i: termos[np.argsort(-grupo, kind="stable")[:10]].tolist()
             for i, grupo in enumerate(modelo.components_)}
    rotulos = {}
    escala = modelo.components_.sum(axis=1)
    with threadpool_limits(limits=4):
        for inicio in range(0, len(textos), 3000):
            lote = textos[inicio:inicio + 3000]
            pesos = modelo.transform(tfidf.transform(lote))
            pesos *= escala
            melhor = np.where(pesos.sum(axis=1) > 0, pesos.argmax(axis=1), -1)
            rotulos.update(zip(lote, melhor.tolist(), strict=True))
    return nomes, rotulos


def vetores_em_cache(textos, encoder, cache, lote, batch_size):
    caminho = cache / f"{lote:05d}.npy"
    if caminho.is_file():
        dados = np.load(caminho, allow_pickle=False)
        if dados.shape == (len(textos), encoder.get_sentence_embedding_dimension()):
            return dados
    dados = gerar_embeddings(textos, encoder, batch_size=batch_size, progresso=False)
    temporario = caminho.with_suffix(".tmp")
    with temporario.open("wb") as arquivo:
        np.save(arquivo, dados, allow_pickle=False)
    temporario.replace(caminho)
    return dados


def atribuir_bertopic(piloto, textos, modelos, cache, batch_size):
    encoder = carregar_encoder(modelos)
    if encoder.device.type == "cuda":
        encoder.half()
        cache = cache / "gpu-fp16"
    else:
        cache = cache / "cpu-fp32"
    cache.mkdir(parents=True, exist_ok=True)
    vetores_piloto = vetores_em_cache(piloto, encoder, cache, 0, batch_size)
    modelo, predicoes = ajustar_bertopic(piloto, vetores_piloto)
    nomes = {int(chave): [termo for termo, _ in valores]
             for chave, valores in modelo.get_topics().items() if chave != -1}
    rotulos = dict(zip(piloto, map(int, predicoes), strict=True))
    restantes = [texto for texto in textos if texto not in rotulos]
    if not nomes:
        rotulos.update(dict.fromkeys(restantes, -1))
        return nomes, rotulos
    total_lotes = (len(restantes) + 999) // 1000
    for numero, inicio in enumerate(range(0, len(restantes), 1000), 1):
        lote = restantes[inicio:inicio + 1000]
        print(f"Lote {numero}/{total_lotes} · {len(rotulos):,} textos já atribuídos", flush=True)
        vetores = vetores_em_cache(lote, encoder, cache, numero, batch_size)
        with threadpool_limits(limits=4):
            rotulos_lote, _ = modelo.transform(lote, embeddings=vetores)
        rotulos.update(zip(lote, map(int, rotulos_lote), strict=True))
    return nomes, rotulos


def descobrir_no_corpus(textos, modelos, cache, batch_size, tamanho_minimo):
    encoder = carregar_encoder(modelos)
    if encoder.device.type == "cuda":
        encoder.half()
        cache = cache / "gpu-fp16"
    else:
        cache = cache / "cpu-fp32"
    cache.mkdir(parents=True, exist_ok=True)
    blocos = []
    for numero, inicio in enumerate(range(0, len(textos), 1000), 1):
        print(f"Vetorização {numero}/{(len(textos) + 999) // 1000}", flush=True)
        blocos.append(vetores_em_cache(textos[inicio:inicio + 1000], encoder, cache, numero, batch_size))
    print(f"Descobrindo tópicos em {len(textos):,} textos distintos", flush=True)
    vetores = np.concatenate(blocos)
    modelo, grupos = ajustar_bertopic(textos, vetores, tamanho_minimo, prever=False)
    nomes = {int(i): [termo for termo, _ in valores]
             for i, valores in modelo.get_topics().items() if i != -1}
    rotulos = dict(zip(textos, map(int, grupos), strict=True))
    return nomes, rotulos, modelo.get_representative_docs()


def registrar_atribuicoes(registros, rotulos):
    for r in registros:
        r["topico"] = rotulos[r["letra"]] if r["letra"] else -2


def exemplos_para_revisao(registros, representativas):
    por_topico = defaultdict(dict)
    for r in registros:
        por_topico[r["topico"]].setdefault(r["letra"], r)
    rng = Random(SEMENTE)
    for topico, por_texto in sorted(por_topico.items()):
        centrais = [letra for letra in representativas.get(topico, []) if letra in por_texto] if topico >= 0 else []
        candidatos = sorted(set(por_texto) - set(centrais))
        sorteados = rng.sample(candidatos, min(5, len(candidatos)))
        for tipo, textos in (("representativa", centrais), ("sorteada", sorteados)):
            for letra in textos:
                r = por_texto[letra]
                yield {"topico": topico, "tipo": tipo, "musica_id": r["musica_id"],
                       "ano": r["ano"], "artista": r["artista"]}


def gravar_csv(caminho, campos, linhas):
    with caminho.open("w", newline="", encoding="utf-8-sig") as arquivo:
        tabela = csv.DictWriter(arquivo, campos, delimiter=";")
        tabela.writeheader()
        tabela.writerows(linhas)


def formar_series(registros):
    grupos = defaultdict(dict)
    artistas = defaultdict(set)
    ultimo_ano_musicbrainz = max((r["ano_musicbrainz"] or 0 for r in registros), default=0)
    for r in registros:
        if r["ano"] is not None:
            celula = ("ano_completo", r["fonte_ano"], str(r["ano"]))
            grupos[celula][r["musica_id"]] = r["topico"]
            if r["artista"]:
                artistas[celula].add(r["artista"])
        datas = [(KAGGLE, r["ano_kaggle_auditado"]), (MUSICBRAINZ, r["ano_musicbrainz"])]
        for fonte, ano in datas:
            if ano is None or r["topico"] == -2:
                continue
            inicio_decada = ano // 10 * 10
            faixa = (period(ano) if fonte == KAGGLE
                     else f"{inicio_decada}-{min(inicio_decada + 9, ultimo_ano_musicbrainz)}")
            for escala, chave in (("ano", str(ano)), ("periodo", faixa)):
                celula = (escala, fonte, chave)
                unidade = r["musica_id"] if fonte == KAGGLE else r["letra"]
                grupos[celula][unidade] = r["topico"]
                if r["artista"]:
                    artistas[celula].add(r["artista"])
    return grupos, artistas


def grafico(series, rotulos, caminho, metodo, ruido=False):
    import matplotlib.pyplot as plt
    import matplotlib.ticker as ticker

    figura, eixos = plt.subplots(2, 1, figsize=(11, 8.3), sharey=True, layout="constrained")
    for fonte, eixo in zip((KAGGLE, MUSICBRAINZ), eixos, strict=True):
        dados = [r for r in series if r["fonte"] == fonte]
        if not dados:
            eixo.set_axis_off()
            continue
        totais = {r["intervalo"]: r["denominador"] for r in dados}
        intervalos = sorted(totais)
        lookup = {(r["intervalo"], r["topico"]): r["percentual"] for r in dados}
        for topico in rotulos:
            eixo.plot(range(len(intervalos)), [lookup.get((faixa, topico), 0) for faixa in intervalos],
                      marker="o", linestyle="--" if topico == -1 else "-", label=rotulos[topico])
        nomes_intervalos = {i: i if fonte == KAGGLE else f"{i[:4]}–{i[-2:]}" for i in intervalos}
        eixo.set_xticks(range(len(intervalos)), [
            f"{nomes_intervalos[i]}\nn={totais[i]:,}".replace(",", ".") for i in intervalos
        ])
        eixo.set_title(fonte, loc="left", fontweight="bold")
        eixo.set_ylabel("% das letras na faixa")
        eixo.yaxis.set_major_formatter(ticker.PercentFormatter(xmax=100, decimals=0))
        eixo.grid(axis="y", alpha=0.25)
    if ruido:
        eixos[0].set_ylim(0, 100)
    else:
        eixos[0].set_ylim(bottom=0)
    if rotulos:
        indices = next((i for i, eixo in enumerate(eixos) if eixo.has_data()), None)
        if indices is not None:
            alcas, nomes = eixos[indices].get_legend_handles_labels()
            figura.legend(alcas, nomes, loc="outside lower center", ncols=2, frameon=False)
    nome_metodo = "BERTopic" if metodo == "bertopic" else "TF-IDF + NMF"
    titulo = "Ruído no agrupamento ao longo do tempo" if ruido else "Tópicos nas letras ao longo do tempo"
    figura.suptitle(f"{titulo} · {nome_metodo}", fontsize=16, fontweight="bold")
    figura.savefig(caminho, dpi=145, bbox_inches="tight")
    plt.close(figura)


def exportar(registros, nomes, destino, metodo, total_piloto, representativas=None, tamanho_minimo=None):
    destino.mkdir(parents=True, exist_ok=True)
    arquivos = ["atribuicoes.csv", "topicos.csv", "por_ano.csv", "por_periodo.csv", "resumo.json", "topicos_no_tempo.png"]
    campos = ["musica_id", "artista", "ano", "fonte_ano", "ano_kaggle_auditado", "ano_musicbrainz", "topico"]
    gravar_csv(destino / arquivos[0], campos, ({k: r[k] for k in campos} for r in registros))
    totais = Counter(r["topico"] for r in registros)
    rotulos = {i: f"{i + 1}. {', '.join(termos[:3])}" for i, termos in sorted(nomes.items())}
    rotulos.update({-1: "Ruído (HDBSCAN)" if metodo == "bertopic" else "Sem componente", -2: "Sem texto"})
    gravar_csv(destino / arquivos[1], ["topico", "rotulo", "termos", "registros", "percentual"], (
        {"topico": i, "rotulo": rotulos[i], "termos": " | ".join(nomes.get(i, [])), "registros": quantidade,
         "percentual": round(100 * quantidade / len(registros), 4)} for i, quantidade in totais.most_common()
    ))
    grupos, artistas = formar_series(registros)
    series = {"ano": [], "periodo": [], "ano_completo": []}
    for celula, atribuicoes in sorted(grupos.items()):
        escala, fonte, intervalo = celula
        contagem = Counter(atribuicoes.values())
        for i in sorted(set(nomes) | {-1} | contagem.keys()):
            series[escala].append({
                "fonte": fonte, "intervalo": intervalo, "topico": i, "rotulo": rotulos[i],
                "letras": contagem[i], "denominador": len(atribuicoes),
                "artistas_dos_registros": len(artistas[celula]),
                "percentual": round(100 * contagem[i] / len(atribuicoes), 4),
            })
    campos_serie = ["fonte", "intervalo", "topico", "rotulo", "letras",
                    "denominador", "artistas_dos_registros", "percentual"]
    gravar_csv(destino / arquivos[2], campos_serie, series["ano"])
    gravar_csv(destino / arquivos[3], campos_serie, series["periodo"])
    arquivos.append("por_ano_completo.csv")
    gravar_csv(destino / arquivos[-1], campos_serie, series["ano_completo"])
    resumo = {
        "metodo": metodo, "grupos_base": len(registros), "letras_ajuste": total_piloto,
        "textos_distintos_com_letra": len({r["letra"] for r in registros if r["letra"]}),
        "com_ano_consolidado": sum(r["ano"] is not None for r in registros),
        "sem_ano_consolidado": sum(r["ano"] is None for r in registros),
        "kaggle_auditado": sum(r["ano_kaggle_auditado"] is not None for r in registros),
        "musicbrainz_com_ano": sum(r["ano_musicbrainz"] is not None for r in registros),
        "sem_topico": totais[-1], "sem_texto": totais[-2],
    }
    if metodo == "bertopic":
        resumo.update({"topicos_encontrados": len(nomes),
                       "percentual_ruido": round(100 * totais[-1] / max(1, len(registros) - totais[-2]), 4)})
    if representativas is not None:
        resumo.update({"modo_descoberta": "direta", "min_cluster_size": tamanho_minimo, "min_samples": 5})
        arquivos.append("exemplos_topicos.csv")
        gravar_csv(destino / arquivos[-1], ["topico", "tipo", "musica_id", "ano", "artista"],
                   exemplos_para_revisao(registros, representativas))
    (destino / arquivos[4]).write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    principais = {i: rotulos[i] for i, _ in Counter(
        r["topico"] for r in registros if r["ano"] is not None and r["topico"] >= 0
    ).most_common(5)}
    if metodo == "nmf" and totais[-1]:
        principais[-1] = rotulos[-1]
    grafico(series["periodo"], principais, destino / arquivos[5], metodo)
    if metodo == "bertopic":
        arquivos.append("ruido_no_tempo.png")
        grafico(series["periodo"], {-1: rotulos[-1]}, destino / arquivos[-1], metodo, ruido=True)
    sufixo = "_datadas_com_ruido" if representativas is not None else "_com_ruido" if metodo == "bertopic" else ""
    pacote = destino / f"resultados_{metodo}{sufixo}.zip"
    with ZipFile(pacote, "w", compression=ZIP_DEFLATED) as arquivo:
        for nome in arquivos:
            arquivo.write(destino / nome, arcname=nome)
    return resumo, pacote


def executar(corpus, destino, metodo="bertopic", cache=None, batch_size=16, limite=None):
    registros, piloto = carregar_corpus(corpus)
    textos_piloto = [r["letra"] for r in piloto]
    if limite is not None:
        ids_piloto = {r["musica_id"] for r in piloto}
        extras = [r for r in registros if r["musica_id"] not in ids_piloto]
        registros = piloto + extras[:limite]
    textos = list(dict.fromkeys(r["letra"] for r in registros if r["letra"]))
    print(f"{len(registros):,} grupos na análise · {len(textos):,} textos distintos", flush=True)
    if metodo == "nmf":
        nomes, rotulos = atribuir_nmf(textos_piloto, textos)
    else:
        with corpus.open("rb") as arquivo:
            assinatura = hashlib.file_digest(arquivo, "sha256").hexdigest()
        pasta_cache = (cache or destino / "cache") / f"{REVISAO_EMBEDDINGS[:12]}-{assinatura}"
        if limite is not None:
            pasta_cache /= f"teste-{limite}"
        nomes, rotulos = atribuir_bertopic(textos_piloto, textos, ROOT / "modelos", pasta_cache, batch_size)
    registrar_atribuicoes(registros, rotulos)
    return exportar(registros, nomes, destino, metodo, len(piloto))


def executar_base_datada(corpus, destino, cache=None, batch_size=16, tamanho_minimo=50):
    with gzip.open(corpus, "rt", encoding="utf-8") as arquivo:
        registros = [r for linha in arquivo if (r := json.loads(linha))["ano"] is not None]
    if not registros or len({r["musica_id"] for r in registros}) != len(registros):
        raise ValueError("A base datada deve conter IDs únicos e anos preenchidos.")
    textos = list(dict.fromkeys(r["letra"] for r in registros if r["letra"]))
    if not 2 <= tamanho_minimo <= len(textos):
        raise ValueError("O tamanho mínimo do tópico precisa estar entre 2 e a quantidade de textos.")
    with corpus.open("rb") as arquivo:
        assinatura = hashlib.file_digest(arquivo, "sha256").hexdigest()
    cache = (cache or destino / "cache") / f"datadas-{REVISAO_EMBEDDINGS[:12]}-{assinatura}"
    nomes, rotulos, representativas = descobrir_no_corpus(textos, ROOT / "modelos", cache, batch_size, tamanho_minimo)
    registrar_atribuicoes(registros, rotulos)
    return exportar(registros, nomes, destino, "bertopic", len(textos), representativas or {}, tamanho_minimo)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--metodo", choices=("bertopic", "nmf"), default="bertopic")
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--teste-extras", type=int)
    args = parser.parse_args()
    resumo, pacote = executar(args.corpus, args.saida, args.metodo, args.cache, args.batch_size, args.teste_extras)
    print(json.dumps(resumo, ensure_ascii=False))
    print(pacote)


if __name__ == "__main__":
    main()
