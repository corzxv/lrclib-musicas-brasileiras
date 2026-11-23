"""Treina e avalia o primeiro classificador de período pelas letras."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import gzip
import hashlib
import json
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from auditar_base import LABELS


ROOT = Path(__file__).resolve().parent
MODELOS = {"maioria": "Classe mais frequente", "linear": "Regressão logística", "rede": "Rede MLP"}


def ler_conjunto(pasta, nome):
    with gzip.open(pasta / f"{nome}.jsonl.gz", "rt", encoding="utf-8") as arquivo:
        registros = [json.loads(linha) for linha in arquivo]
    ids = [r["musica_id_lrclib"] for r in registros]
    letras = [r["letra"] for r in registros]
    classes = np.array([r["periodo"] for r in registros])
    if len(ids) != len(set(ids)) or set(classes) != set(LABELS) or not all(letras):
        raise ValueError(f"IDs repetidos, períodos divergentes ou letras vazias em {nome}.")
    return ids, letras, classes


def f1(real, previsto):
    return float(f1_score(real, previsto, labels=LABELS, average="macro", zero_division=0))


def avaliar(real, previsto):
    precisao, revocacao, f1_classe, suporte = precision_recall_fscore_support(
        real, previsto, labels=LABELS, zero_division=0
    )
    return {
        "registros": len(real),
        "acuracia": float(accuracy_score(real, previsto)),
        "f1_macro": float(np.mean(f1_classe)),
        "por_periodo": {
            classe: {"registros": int(n), "precisao": float(p), "revocacao": float(r), "f1": float(f)}
            for classe, n, p, r, f in zip(LABELS, suporte, precisao, revocacao, f1_classe)
        },
        "matriz_confusao": confusion_matrix(real, previsto, labels=LABELS).tolist(),
    }


def recortes(pasta, ids, real, previsoes):
    with (pasta / "manifesto.csv").open(encoding="utf-8-sig", newline="") as arquivo:
        manifesto = {
            r["musica_id_lrclib"]: r for r in csv.DictReader(arquivo, delimiter=";")
            if r["conjunto"] == "teste"
        }
    if manifesto.keys() != set(ids) or any(manifesto[i]["periodo"] != y for i, y in zip(ids, real)):
        raise ValueError("O manifesto diverge do teste.")
    generos = defaultdict(list)
    sem_sinal, sinalizados = [], []
    for i, musica in enumerate(ids):
        linha = manifesto[musica]
        generos[linha["genero_kaggle"]].append(i)
        (sinalizados if json.loads(linha["motivos_revisao"]) else sem_sinal).append(i)

    def medir(indices):
        if not indices:
            return None
        efetivos = real[indices]
        return {
            "registros": len(indices),
            "periodos_no_recorte": dict(Counter(efetivos)),
            "acuracia": {nome: float(accuracy_score(efetivos, y[indices])) for nome, y in previsoes.items()},
        }

    return {
        "generos_com_ao_menos_30_grupos": {
            genero: medir(indices) for genero, indices in sorted(generos.items(), key=lambda par: -len(par[1]))
            if len(indices) >= 30
        },
        "sem_sinalizacao_auditoria": medir(sem_sinal),
        "com_sinalizacao_auditoria": medir(sinalizados),
    }


def treinar(pasta, saida, semente):
    inicio = perf_counter()
    _, letras_treino, y_treino = ler_conjunto(pasta, "treino")
    _, letras_validacao, y_validacao = ler_conjunto(pasta, "validacao")
    vetorizador = TfidfVectorizer(
        ngram_range=(1, 2), min_df=3, max_features=12000, sublinear_tf=True, dtype=np.float32
    )
    print("Ajustando o vocabulário no treino...", flush=True)
    x_treino = vetorizador.fit_transform(letras_treino)
    x_validacao = vetorizador.transform(letras_validacao)
    modelos = {
        "maioria": DummyClassifier(strategy="most_frequent").fit(x_treino, y_treino),
        "linear": LogisticRegression(max_iter=500).fit(x_treino, y_treino),
    }
    rede = MLPClassifier(
        hidden_layer_sizes=(48,), solver="adam", alpha=0.01, batch_size=256,
        learning_rate_init=0.002, random_state=semente,
    )
    melhor_f1 = -1.0
    historico = []
    for epoca in range(1, 17):
        rede.partial_fit(x_treino, y_treino, classes=LABELS)
        resultado = f1(y_validacao, rede.predict(x_validacao))
        historico.append({"epoca": epoca, "f1_macro_validacao": resultado, "perda_treino": float(rede.loss_)})
        print(f"MLP, época {epoca:02d}, F1 macro na validação {resultado:.4f}", flush=True)
        if resultado > melhor_f1:
            melhor_f1, melhor_epoca = resultado, epoca
            modelos["rede"] = deepcopy(rede)

    validacao = {nome: avaliar(y_validacao, m.predict(x_validacao)) for nome, m in modelos.items()}
    escolhido = max(validacao, key=lambda nome: validacao[nome]["f1_macro"])
    print(f"Seleção pela validação: {MODELOS[escolhido]}. Avaliando o teste reservado...", flush=True)
    ids_teste, letras_teste, y_teste = ler_conjunto(pasta, "teste")
    x_teste = vetorizador.transform(letras_teste)
    previsoes = {nome: m.predict(x_teste) for nome, m in modelos.items()}
    teste = {nome: avaliar(y_teste, y) for nome, y in previsoes.items()}

    def sha256(caminho):
        with caminho.open("rb") as arquivo:
            return hashlib.file_digest(arquivo, "sha256").hexdigest()
    relatorio = {
        "alvo": "Faixa do ano informado no Kaggle para a versão representante",
        "entrada": "letra", "ordem_periodos": LABELS, "semente": semente,
        "versoes": {"scikit-learn": sklearn.__version__, "numpy": np.__version__},
        "sha256_entradas": {nome: sha256(pasta / nome) for nome in (
            "treino.jsonl.gz", "validacao.jsonl.gz", "teste.jsonl.gz", "manifesto.csv"
        )},
        "termos_tfidf": len(vetorizador.vocabulary_), "modelo_escolhido_pela_validacao": escolhido,
        "melhor_epoca_mlp": melhor_epoca, "historico_mlp": historico,
        "validacao": validacao, "teste": teste, "diagnostico_teste": recortes(pasta, ids_teste, y_teste, previsoes),
        "segundos": round(perf_counter() - inicio, 2),
    }
    saida.mkdir(parents=True, exist_ok=True)
    for nome in ("linear", "rede"):
        arquivo = saida / f"modelo_{nome}.joblib"
        joblib.dump(Pipeline([("tfidf", vetorizador), ("classificador", modelos[nome])]), arquivo, compress=3)
    with (saida / "previsoes_teste.csv").open("w", encoding="utf-8-sig", newline="") as arquivo:
        writer = csv.writer(arquivo, delimiter=";")
        writer.writerow(["musica_id_lrclib", "periodo_real", *MODELOS])
        writer.writerows(zip(ids_teste, y_teste, *(previsoes[nome] for nome in MODELOS)))
    (saida / "metricas.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for nome, dados in teste.items():
        print(f"{MODELOS[nome]} | teste: acurácia {dados['acuracia']:.2%}, F1 macro {dados['f1_macro']:.4f}")
    print(f"Consulte: {saida}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dados", type=Path, default=ROOT / "resultados_treino")
    parser.add_argument("--saida", type=Path, default=ROOT / "resultados_piloto_rede")
    parser.add_argument("--semente", type=int, default=20261123)
    args = parser.parse_args()
    with threadpool_limits(limits=2):
        treinar(args.dados, args.saida, args.semente)
