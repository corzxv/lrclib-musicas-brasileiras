"""Compara a coerência dos três resultados do piloto nas letras reservadas."""

import csv
from collections import Counter
from itertools import combinations
import json
from math import log
import re
from statistics import mean

from analisar_temas import aprender_temas
from descobrir_topicos import carregar_amostra, sortear_por_periodo
from preparar_corpus_topicos import SAIDA


JANELA = 20
TERMO = re.compile(r"(?u)\b[^\W\d_]{2,}\b")


def ler_bertopic(caminho):
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        return {
            row["topico"]: row["termos"].split(" | ")
            for row in csv.DictReader(arquivo, delimiter=";")
            if row["topico"] != "-1"
        }


def calcular_coerencia(modelos, letras):
    pares_por_topico = {}
    for modelo, topicos in modelos.items():
        for topico, termos in topicos.items():
            palavras = [termo for termo in termos if TERMO.fullmatch(termo)][:5]
            if len(palavras) < 5:
                raise ValueError(f"Tópico {modelo}/{topico} tem menos de cinco termos individuais.")
            pares_por_topico[modelo, topico] = list(combinations(sorted(palavras), 2))

    pares = {par for grupo in pares_por_topico.values() for par in grupo}
    vocabulario = {termo for par in pares for termo in par}
    total = 0
    frequencias = Counter()
    coocorrencias = Counter()
    for letra in letras:
        tokens = TERMO.findall(letra.lower())
        for inicio in range(max(1, len(tokens) - JANELA + 1)):
            presentes = vocabulario.intersection(tokens[inicio:inicio + JANELA])
            frequencias.update(presentes)
            coocorrencias.update(par for par in combinations(sorted(presentes), 2) if par in pares)
            total += 1

    npmi = {}
    for a, b in pares:
        juntos = coocorrencias[a, b]
        if juntos == 0:
            npmi[a, b] = -1.0
        elif juntos == total:
            npmi[a, b] = 0.0
        else:
            npmi[a, b] = log(juntos * total / (frequencias[a] * frequencias[b])) / -log(juntos / total)
    medidas = {}
    for modelo, topicos in modelos.items():
        por_topico = {
            topico: mean(npmi[par] for par in pares_por_topico[modelo, topico]) for topico in topicos
        }
        medidas[modelo] = {
            "npmi_medio": mean(por_topico.values()) if por_topico else None,
            "por_topico": por_topico,
        }
    return medidas, total


def main():
    pasta = SAIDA.parent
    piloto = pasta / "piloto_500"
    amostra = carregar_amostra(SAIDA)
    recorte = sortear_por_periodo(amostra, 100)
    temas_nmf, _, _ = aprender_temas([dict(r, conjunto="treino") for r in recorte])
    modelos = {
        "nmf": {tema["tema"]: tema["termos"] for tema in temas_nmf},
        "bertopic": ler_bertopic(piloto / "topicos.csv"),
        "bertopic_sem_repeticoes": ler_bertopic(pasta / "piloto_500_sem_repeticoes" / "topicos.csv"),
    }
    ids_piloto = {r["musica_id_lrclib"] for r in recorte}
    letras = [r["letra"] for r in amostra if r["musica_id_lrclib"] not in ids_piloto]
    medidas, janelas = calcular_coerencia(modelos, letras)
    saida = {"letras_referencia": len(letras), "janela_tokens": JANELA, "janelas": janelas, "modelos": medidas}
    (pasta / "coerencia_piloto.json").write_text(json.dumps(saida, indent=2) + "\n", encoding="utf-8")
    for modelo, resultado in medidas.items():
        npmi_medio = resultado["npmi_medio"]
        print(f"{modelo} | NPMI médio {npmi_medio:.3f}" if npmi_medio is not None else f"{modelo} | sem tópicos")


if __name__ == "__main__":
    main()
