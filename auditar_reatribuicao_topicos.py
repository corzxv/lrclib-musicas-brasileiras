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
