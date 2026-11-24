"""Prepara a amostra e o notebook Colab do piloto de classificação de temas."""

# INÍCIO DO CÓDIGO DO NOTEBOOK
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

TEMAS = {
    "romance": "Afeto, compromisso, amor correspondido ou desejo de uma relação.",
    "desilusao": "Fim da relação, rejeição, infidelidade ou sofrimento amoroso.",
    "flerte_intimidade": "Paquera, desejo físico ou intimidade sexual como assunto da letra.",
    "vida_rural": "Vida no campo, roça, trabalho rural ou identidade caipira. Paisagem isolada não basta.",
    "festa_bebida": "Festa, dança, bar ou bebida como parte relevante da situação narrada.",
    "protesto": "Crítica política ou social, desigualdade, repressão ou resistência coletiva.",
}
SEMENTE = 20261124


def ler_amostra(arquivo):
    with ZipFile(arquivo) as pacote:
        with pacote.open("amostra.jsonl") as linhas:
            amostra = [json.loads(linha) for linha in linhas]
    if len({r["id"] for r in amostra}) != len(amostra):
        raise ValueError("A amostra contém IDs repetidos.")
    if len({r["letra_hash"] for r in amostra}) != len(amostra):
        raise ValueError("A amostra contém textos normalizados repetidos.")
    return amostra


def ler_rotulos(caminho, amostra):
    if not caminho.exists():
        return {}
    ids = {r["id"] for r in amostra}
    dados = {}
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        linhas = csv.DictReader(arquivo, delimiter=";")
        if linhas.fieldnames != ["id", *TEMAS]:
            raise ValueError("Use o CSV de anotações gerado pelo notebook.")
        for linha in linhas:
            ident = linha["id"]
            if ident not in ids or ident in dados:
                raise ValueError(f"ID inválido ou repetido no CSV: {ident}")
            valores = [linha[t] for t in TEMAS]
            if any(v not in ("0", "1") for v in valores):
                raise ValueError(f"Os rótulos devem ser 0 ou 1 para todos os temas. ID: {ident}")
            dados[ident] = [int(v) for v in valores]
    return dados


def salvar_rotulos(caminho, dados):
    temp = caminho.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as arquivo:
        writer = csv.writer(arquivo, delimiter=";")
        writer.writerow(["id", *TEMAS])
        writer.writerows([ident, *valores] for ident, valores in dados.items())
    temp.replace(caminho)


def anotar(amostra, caminho, limite=10, perguntar=input, mostrar=print):
    dados = ler_rotulos(caminho, amostra)
    temas = list(TEMAS)
    lidas = 0
    for r in amostra:
        if r["id"] in dados:
            continue
        if lidas >= limite:
            break
        lidas += 1
        mostrar(f"\nLetra {lidas} de até {limite} nesta rodada\n")
        mostrar(r["letra"])
        for i, tema in enumerate(temas, 1):
            mostrar(f"{i}. {tema} | {TEMAS[tema]}")
        while True:
            resposta = perguntar("Temas (ex. 1 3), 0 = nenhum, ? = pular, s = sair: ").strip().lower()
            if resposta == "s":
                return len(dados)
            if resposta == "?":
                break
            opcoes = set(resposta.replace(",", " ").split())
            if resposta == "0" or (opcoes and opcoes <= {str(i) for i in range(1, len(temas)+1)}):
                dados[r["id"]] = [int(str(i) in opcoes) for i in range(1, len(temas)+1)]
                salvar_rotulos(caminho, dados)
                break
            mostrar("Digite números da lista, 0, ? ou s.")
    return len(dados)


def avaliar(amostra, rotulos):
    import numpy as np
    from sklearn.dummy import DummyClassifier
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import precision_recall_fscore_support
    from sklearn.model_selection import GroupShuffleSplit
    from sklearn.neural_network import MLPClassifier
    from threadpoolctl import threadpool_limits

    revisadas = [r for r in amostra if r["id"] in rotulos]
    artistas = [r["artista_ref"] for r in revisadas]
    if len(revisadas) < 120 or len(set(artistas)) < 12:
        raise ValueError("Para um primeiro teste, rotule pelo menos 120 letras de 12 artistas. Busque diversos temas.")
    y = np.array([rotulos[r["id"]] for r in revisadas], dtype=int)
    texto = [r["letra"] for r in revisadas]
    # Divisão única e fixa, sem escolher o teste com base no desempenho.
    treino, teste = next(GroupShuffleSplit(test_size=.25, n_splits=1, random_state=SEMENTE)
                         .split(texto, groups=artistas))
    assert not {artistas[i] for i in treino} & {artistas[i] for i in teste}
    resultados = []
    with threadpool_limits(limits=2):
        vetor = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=6000, sublinear_tf=True)
        x_treino = vetor.fit_transform(texto[i] for i in treino)
        x_teste = vetor.transform(texto[i] for i in teste)
        for j, tema in enumerate(TEMAS):
            yt, ye = y[treino, j], y[teste, j]
            npos, ptest = int(yt.sum()), int(ye.sum())
            resultado = {
                "tema": tema, "positivos_treino": npos, "positivos_teste": ptest,
                "negativos_treino": len(yt)-npos, "negativos_teste": len(ye)-ptest,
            }
            if min(npos, ptest, len(yt)-npos, len(ye)-ptest) < 3:
                resultados.append({**resultado, "status": "poucos_exemplos_na_divisao"})
                continue
            modelo = {
                "maioria": DummyClassifier(strategy="most_frequent"),
                "linear": LogisticRegression(class_weight="balanced", max_iter=500),
                "rede": MLPClassifier(hidden_layer_sizes=(24,), alpha=.1, solver="lbfgs",
                                      max_iter=250, random_state=SEMENTE),
            }
            for nome, estimador in modelo.items():
                estimador.fit(x_treino, yt)
                previsao = estimador.predict(x_teste)
                p, r, f, _ = precision_recall_fscore_support(ye, previsao, average="binary", zero_division=0)
                resultados.append({**resultado, "status": "avaliado", "modelo": nome,
                                   "precisao": float(p), "revocacao": float(r), "f1": float(f)})
    return {
        "revisadas": len(revisadas), "treino": len(treino), "teste": len(teste),
        "artistas_treino": len({artistas[i] for i in treino}), "artistas_teste": len({artistas[i] for i in teste}),
        "semente": SEMENTE, "resultados": resultados,
    }
# FIM DO CÓDIGO DO NOTEBOOK


def preparar_amostra(fonte, destino):
    import gzip
    import random
    import unicodedata
    from zipfile import ZIP_DEFLATED

    from diagnosticar_selecao import clean_words
    from preparar_treino import limpar_letra

    generos = ("mpb", "samba", "sertanejo", "rock")
    celulas = {(decada, genero): [] for decada in range(1970, 2030, 10) for genero in generos}
    with gzip.open(fonte, "rt", encoding="utf-8") as arquivo:
        for linha in arquivo:
            r = json.loads(linha)
            if r["cobertura"] != "ano_e_genero" or not 1970 <= r["ano"] <= 2026:
                continue
            tags = {g.strip().casefold() for g in r["generos"]}
            for genero in tags.intersection(generos):
                celulas[r["decada"], genero].append(r)
    rng = random.Random(SEMENTE)
    escolhidas = []
    usados = set()
    textos = set()
    grupos_artista = Counter()
    for (decada, genero), registros in sorted(celulas.items(), key=lambda par: (len(par[1]), par[0])):
        restantes = defaultdict(list)
        por_artista = Counter()
        for r in registros:
            restantes[r["artista_ref"]].append(r)
        for itens in restantes.values():
            itens.sort(key=lambda r: r["musica_id"])
            rng.shuffle(itens)
        preenchidas = 0
        while restantes and preenchidas < 15:
            artista = min(restantes, key=lambda a: (por_artista[a], grupos_artista[a], a))
            r = restantes[artista].pop()
            if not restantes[artista]:
                del restantes[artista]
            if r["musica_id"] in usados:
                continue
            letra = limpar_letra(r["letra"])
            chave = hashlib.sha256(" ".join(clean_words(unicodedata.normalize("NFC", letra))).encode()).hexdigest()
            if not letra or chave in textos:
                continue
            usados.add(r["musica_id"])
            textos.add(chave)
            por_artista[artista] += 1
            grupos_artista[artista] += 1
            preenchidas += 1
            escolhidas.append({
                "id": r["musica_id"], "artista_ref": artista, "ano": r["ano"], "decada": decada,
                "genero_amostragem": genero, "fonte_ano": r["fonte_ano"],
                "fonte_genero": r["fonte_genero"], "letra_hash": chave, "letra": letra,
            })
        if preenchidas < 15:
            raise ValueError(f"{genero} em {decada}: {preenchidas} textos disponíveis após deduplicação.")
    rng.shuffle(escolhidas)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temp = destino.with_suffix(".tmp")
    with ZipFile(temp, "w", compression=ZIP_DEFLATED) as pacote:
        pacote.writestr("amostra.jsonl", "".join(json.dumps(r, ensure_ascii=False)+"\n" for r in escolhidas))
    temp.replace(destino)
    print(f"{len(escolhidas)} letras de {len(grupos_artista)} artistas em {destino}")


def gerar_notebook(destino):
    from textwrap import dedent

    fonte = Path(__file__).read_text(encoding="utf-8")
    codigo = fonte.split("# INÍCIO DO CÓDIGO DO NOTEBOOK\n", 1)[1].split("# FIM DO CÓDIGO DO NOTEBOOK", 1)[0]
    cells = []

    def celula(tipo, conteudo):
        nome = f"piloto-{len(cells)+1:02}"
        texto = dedent(conteudo).strip()
        valor = {"id": nome, "cell_type": tipo, "metadata": {}, "source": texto.splitlines(keepends=True)}
        if tipo == "code":
            compile(texto, nome, "exec")
            valor.update(outputs=[], execution_count=None)
        cells.append(valor)

    celula("markdown", """
        # Piloto de classificação de assuntos nas letras brasileiras

        O modelo recebe a letra e reconhece até seis temas que podem coexistir. A amostra contém 360 letras, com 15 por combinação de gênero e década, de 1970 a 2026. É uma amostra de trabalho para avaliar os rótulos e o modelo. As datas são de lançamento ou de catálogo.

        Abra o notebook no Colab em CPU. Execute a seção de preparação e envie o ZIP de entrada. Repita a célula de anotação para avançar. A última seção fica disponível assim que houver exemplos revisados suficientes.
    """)
    celula("code", codigo)
    celula("code", """
        AMOSTRA = Path("amostra_temas_colab.zip")
        ROTULOS = Path("rotulos_piloto.csv")
        if not AMOSTRA.is_file():
            from google.colab import files
            enviados = files.upload()
            if AMOSTRA.name not in enviados:
                raise FileNotFoundError(f"Envie o arquivo {AMOSTRA.name}.")
            AMOSTRA.write_bytes(enviados[AMOSTRA.name])
        amostra = ler_amostra(AMOSTRA)
        print(f"{len(amostra)} letras. {len(ler_rotulos(ROTULOS, amostra))} já revisadas.")
    """)
    celula("markdown", """
        ## Anotar letras

        Leia a letra inteira e marque os assuntos relevantes para ela. Use, por exemplo, os números 1 e 3 se dois temas se aplicarem. Use 0 se nenhum aparecer de modo relevante. Digite ? para deixar um caso em aberto nesta rodada, ou s para encerrar. A letra aparece sem título, artista, gênero e ano para reduzir a influência desses metadados na decisão.

        Faça primeiro uma rodada de 10. Cada resposta é salva no CSV na sessão. Baixe o CSV ao terminar, pois o ambiente do Colab é temporário.
    """)
    celula("code", """
        NESTA_RODADA = 10
        print(f"Revisadas no total: {anotar(amostra, ROTULOS, NESTA_RODADA)}/{len(amostra)}")
    """)
    celula("code", """
        def baixar_rotulos():
            from google.colab import files
            files.download(str(ROTULOS))

        def restaurar_rotulos():
            from google.colab import files
            from tempfile import TemporaryDirectory

            with TemporaryDirectory() as pasta:
                enviados = files.upload(target_dir=pasta)
                if len(enviados) != 1:
                    raise ValueError("Envie apenas um CSV de rótulos.")
                dados = ler_rotulos(Path(next(iter(enviados))), amostra)
            atuais = ler_rotulos(ROTULOS, amostra)
            divergencias = [ident for ident in atuais.keys() & dados.keys() if atuais[ident] != dados[ident]]
            if divergencias:
                raise ValueError("O arquivo tem respostas diferentes das já salvas nesta sessão.")
            salvar_rotulos(ROTULOS, {**atuais, **dados})
            print(f"{len(atuais.keys() | dados.keys())} revisões disponíveis.")

        # Remova o # da linha desejada e execute esta célula.
        # baixar_rotulos()
        # restaurar_rotulos()
    """)
    celula("markdown", """
        ## Avaliar os modelos

        A referência escolhe a resposta mais comum para cada tema. Comparamos com regressão logística e uma rede pequena (MLP), usando só o texto. Os artistas do teste ficam fora do treino. O notebook reporta precisão, revocação e F1 por tema, além da quantidade de exemplos positivos e negativos. Um tema com suporte muito pequeno fica aguardando novos rótulos.

        Com 120 revisões e 12 artistas, esta seção permite iniciar um diagnóstico. A meta de 360 permite distribuir a revisão pelos gêneros e décadas. Nessa fase, os resultados ajudam a melhorar os rótulos e a medir o classificador. A análise histórica requer uma avaliação adequada por tema, gênero e período.
    """)
    celula("code", """
        rotulos = ler_rotulos(ROTULOS, amostra)
        if len(rotulos) < 120 or len({r["artista_ref"] for r in amostra if r["id"] in rotulos}) < 12:
            print(f"{len(rotulos)} revisadas. Para o teste inicial, alcance 120 letras de pelo menos 12 artistas.")
        else:
            relatorio = avaliar(amostra, rotulos)
            Path("metricas_piloto_temas.json").write_text(
                json.dumps(relatorio, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8"
            )
            print(json.dumps(relatorio, ensure_ascii=False, indent=2))
    """)
    valor = {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
             "metadata": {"kernelspec": {"name": "python3", "language": "python", "display_name": "Python 3"},
                          "colab": {"provenance": []}}}
    destino.write_text(json.dumps(valor, ensure_ascii=False, indent=1)+"\n", encoding="utf-8")


if __name__ == "__main__":
    raiz = Path(__file__).resolve().parent
    preparar_amostra(raiz / "resultados_base_metadados/base_brasileira_letras.jsonl.gz",
                     raiz / "resultados_piloto_temas/amostra_temas_colab.zip")
    gerar_notebook(raiz / "Piloto_de_Temas_Colab.ipynb")
