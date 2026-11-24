"""Prepara a amostra e o notebook Colab do piloto de classificação de temas."""

# INÍCIO DO CÓDIGO DO NOTEBOOK
from collections import Counter, defaultdict
import csv
import hashlib
from io import StringIO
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
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        return ler_rotulos_csv(arquivo, amostra)


def ler_rotulos_csv(arquivo, amostra):
    ids = {r["id"] for r in amostra}
    dados = {}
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


def carregar_pacote(caminho_zip, caminho_rotulos):
    amostra = ler_amostra(caminho_zip)
    atuais = ler_rotulos(caminho_rotulos, amostra)
    sugestoes, assistidos = {}, set()
    with ZipFile(caminho_zip) as pacote:
        if "revisao.json" in pacote.namelist():
            revisao = json.loads(pacote.read("revisao.json"))
            sugestoes = revisao["sugestoes"]
            assistidos = set(revisao["assistidos"]) | set(sugestoes)
            ids = {r["id"] for r in amostra}
            if not assistidos <= ids:
                raise ValueError("O lote de sugestões está ligado a outra amostra.")
        if "rotulos_piloto.csv" in pacote.namelist():
            texto = pacote.read("rotulos_piloto.csv").decode("utf-8-sig")
            originais = ler_rotulos_csv(StringIO(texto, newline=""), amostra)
            # Rótulos já editados nesta sessão prevalecem sobre a cópia no ZIP.
            atuais = {**originais, **atuais}
            salvar_rotulos(caminho_rotulos, atuais)
    return amostra, sugestoes, assistidos, atuais


def carregar_rotulos_assistente(arquivo, amostra):
    with ZipFile(arquivo) as pacote:
        if "rotulos_assistente.json" not in pacote.namelist():
            return {}
        dados = json.loads(pacote.read("rotulos_assistente.json"))
    ids = {r["id"] for r in amostra}
    for ident, valores in dados.items():
        if ident not in ids or len(valores) != len(TEMAS) or any(type(v) is not int or v not in (0, 1) for v in valores):
            raise ValueError(f"Rótulo do assistente inválido: {ident}")
    return dados


def anotar(amostra, caminho, limite=10, perguntar=input, mostrar=print, sugestoes=None):
    dados = ler_rotulos(caminho, amostra)
    sugestoes = sugestoes or {}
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
        sugestao = sugestoes.get(r["id"])
        if sugestao is not None:
            nomes = [temas[i-1] for i in sugestao["temas"]]
            mostrar(f"Sugestão: {', '.join(nomes) or 'nenhum dos seis temas'}.")
            mostrar(sugestao["motivo"])
        while True:
            opcoes_prompt = "Enter = aceitar, " if sugestao is not None else ""
            resposta = perguntar(f"{opcoes_prompt}números = corrigir, 0 = nenhum, ? = pular, s = sair: ").strip().lower()
            if resposta == "" and sugestao is not None:
                resposta = " ".join(map(str, sugestao["temas"])) or "0"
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


def avaliar(amostra, rotulos, assistidos=(), *, modo="independente"):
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
    if modo not in ("independente", "exploratorio"):
        raise ValueError("Modo de avaliação inválido.")
    # No teste independente entram somente respostas humanas sem sugestões prévias.
    cega = [i for i, r in enumerate(revisadas) if r["id"] not in assistidos]
    if modo == "independente" and (len(cega) < 24 or len({artistas[i] for i in cega}) < 8):
        raise ValueError("Para avaliar, inclua pelo menos 24 anotações sem sugestões, de 8 artistas.")
    elegiveis = cega if modo == "independente" else list(range(len(revisadas)))
    _, teste_local = next(GroupShuffleSplit(test_size=.25, n_splits=1, random_state=SEMENTE)
                          .split(elegiveis, groups=[artistas[i] for i in elegiveis]))
    teste = [elegiveis[i] for i in teste_local]
    artistas_teste = {artistas[i] for i in teste}
    treino = [i for i, artista in enumerate(artistas) if artista not in artistas_teste]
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
                "linear": LogisticRegression(max_iter=500),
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
        "modo": modo, "revisadas_sem_sugestao": len(cega),
        "referencias_assistidas_no_teste": sum(revisadas[i]["id"] in assistidos for i in teste),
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

        Abra o notebook no Colab em CPU. Para rodar o piloto já rotulado, execute as duas primeiras células de código, envie `pacote_treino_colab.zip` e execute a última célula. A célula de anotação é opcional nesse fluxo. Para trabalhar com a amostra sem os novos rótulos, envie o ZIP de amostra ou de revisão.
    """)
    celula("code", codigo)
    celula("code", """
        AMOSTRA = Path("pacote_treino_colab.zip")
        ROTULOS = Path("rotulos_piloto.csv")
        for nome in ("pacote_revisao_colab.zip", "amostra_temas_colab.zip"):
            if not AMOSTRA.is_file() and Path(nome).is_file():
                AMOSTRA = Path(nome)
        if not AMOSTRA.is_file():
            from google.colab import files
            enviados = files.upload()
            if len(enviados) != 1:
                raise ValueError("Envie apenas um ZIP de treino, revisão ou amostra.")
            AMOSTRA.write_bytes(next(iter(enviados.values())))
        amostra, sugestoes, assistidos, rotulos = carregar_pacote(AMOSTRA, ROTULOS)
        rotulos_assistente = carregar_rotulos_assistente(AMOSTRA, amostra)
        print(f"{len(amostra)} letras na amostra, {len(rotulos)} respostas humanas e "
              f"{len(rotulos_assistente.keys() - rotulos.keys())} classificações preliminares do assistente.")
    """)
    celula("markdown", """
        ## Anotar letras

        Leia a letra inteira e confirme os assuntos relevantes. Quando houver uma sugestão, pressione **Enter** para aceitar ou digite os números corretos, separados por espaço. Use 0 se nenhum tema aparecer de modo relevante. Digite ? para pular ou s para encerrar. A letra aparece sem título, artista, gênero e ano.

        Faça primeiro uma rodada de 10. Cada resposta é salva no CSV na sessão. Baixe o CSV ao terminar, pois o ambiente do Colab é temporário.
    """)
    celula("code", """
        NESTA_RODADA = 10
        print(f"Revisadas no total: {anotar(amostra, ROTULOS, NESTA_RODADA, sugestoes=sugestoes)}/{len(amostra)}")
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

        A seção pede 120 letras rotuladas de 12 artistas. No modo exploratório, a rede aprende com o conjunto de rótulos disponíveis e a nota mede concordância com essas referências, que incluem o assistente. As respostas humanas prevalecem nos IDs compartilhados. Para uma avaliação independente, selecione o modo independente. Nesse caso, o teste aceita apenas respostas sem sugestões e a seção pede pelo menos 24 dessas respostas, de 8 artistas.
    """)
    celula("code", """
        MODO = "exploratorio" if rotulos_assistente else "independente"
        humanos = ler_rotulos(ROTULOS, amostra)
        rotulos = {**rotulos_assistente, **humanos}
        assistidos_treino = assistidos | (rotulos_assistente.keys() - humanos.keys())
        if len(rotulos) < 120 or len({r["artista_ref"] for r in amostra if r["id"] in rotulos}) < 12:
            print(f"{len(rotulos)} revisadas. Para o teste inicial, alcance 120 letras de pelo menos 12 artistas.")
        elif MODO == "independente" and (sum(ident not in assistidos_treino for ident in rotulos) < 24 or len({r["artista_ref"] for r in amostra if r["id"] in rotulos and r["id"] not in assistidos_treino}) < 8):
            print("Ainda faltam anotações sem sugestões para o teste. Alcance 24 letras sem sugestões, de 8 artistas.")
        else:
            relatorio = avaliar(amostra, rotulos, assistidos_treino, modo=MODO)
            relatorio["rotulos_humanos"] = len(humanos)
            relatorio["rotulos_assistente"] = len(rotulos_assistente.keys() - humanos.keys())
            relatorio["positivos_total"] = dict(zip(TEMAS, map(sum, zip(*rotulos.values()))))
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
