"""Prepara o notebook para descobrir tópicos diretamente na base com ano."""

import gzip
import json
from textwrap import dedent
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from gerar_colab_evolucao_topicos import MODULOS
from preparar_evolucao_topicos import CORPUS, PASTA, ROOT, preparar


DADOS = PASTA / "dados_topicos_datados_com_ruido.zip"
NOTEBOOK = ROOT / "Topicos_Base_Datada_Colab.ipynb"
CORPUS_DATADO = "corpus_datado.jsonl.gz"


def empacotar():
    if not CORPUS.is_file():
        preparar()
    temporario = DADOS.with_suffix(".tmp")
    total = 0
    with ZipFile(temporario, "w", compression=ZIP_STORED) as pacote:
        with (
            gzip.open(CORPUS, "rt", encoding="utf-8") as origem,
            pacote.open(CORPUS_DATADO, "w", force_zip64=True) as membro,
            gzip.GzipFile(fileobj=membro, mode="wb", compresslevel=4, mtime=0) as destino,
        ):
            for linha in origem:
                if json.loads(linha)["ano"] is not None:
                    destino.write(linha.encode("utf-8"))
                    total += 1
        for nome in MODULOS:
            pacote.write(ROOT / nome, nome, compress_type=ZIP_DEFLATED)
    temporario.replace(DADOS)
    return total


def criar(total):
    celulas = []
    total_pt = f"{total:,}".replace(",", ".")

    def adicionar(tipo, conteudo):
        texto = dedent(conteudo).strip()
        celula = {"cell_type": tipo, "id": f"datadas-{len(celulas):02d}", "metadata": {},
                  "source": texto.splitlines(keepends=True)}
        if tipo == "code":
            compile(texto, celula["id"], "exec")
            celula.update(execution_count=None, outputs=[])
        celulas.append(celula)

    adicionar("markdown", f"""
        # Descoberta de tópicos nas letras com ano

        O BERTopic descobre tópicos diretamente nos textos dos **{total_pt} grupos de música e artista com ano disponível**. Textos limpos idênticos entram uma vez no agrupamento. Ano e gênero ficam fora das entradas do modelo.

        O código -1 indica ruído, ou seja, textos que o HDBSCAN deixou fora dos grupos. Esses registros entram na contagem do corpus e nos denominadores das curvas. O notebook mostra os tópicos e o percentual de ruído em gráficos separados.

        No Colab, escolha uma GPU, clique em **Executar tudo** e envie **{DADOS.name}**. O ZIP de saída traz os termos, as atribuições por registro, exemplos por tópico e os gráficos.
    """)
    adicionar("code", """
        #@title 1. Configurar a execução
        from pathlib import Path
        import subprocess
        import sys
        import torch

        TAMANHO_MINIMO = 50 #@param {type:"integer"}
        CACHE_NO_DRIVE = False #@param {type:"boolean"}
        BAIXAR = True #@param {type:"boolean"}
        ARQUIVO = Path("dados_topicos_datados_com_ruido.zip")
        ENTRADA = Path("entrada_topicos_datados")
        SAIDA = Path(f"resultados_topicos_datados_{TAMANHO_MINIMO}")
        CACHE = Path("cache_topicos_datados")

        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q",
                               "bertopic==0.17.4", "transformers<5", "sentence-transformers<6", "matplotlib>=3.8"])
        BATCH_SIZE = 32 if torch.cuda.is_available() else 16
        print("Ambiente:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
        if CACHE_NO_DRIVE:
            from google.colab import drive
            drive.mount("/content/drive")
            CACHE = Path("/content/drive/MyDrive/cache_topicos_datados")
    """)
    adicionar("code", f"""
        #@title 2. Carregar as letras com ano
        from shutil import copyfileobj
        from zipfile import ZipFile

        if not ARQUIVO.is_file():
            from google.colab import files
            files.upload()
        if not ARQUIVO.is_file():
            raise FileNotFoundError(f"Envie {{ARQUIVO.name}} com o nome original.")

        ENTRADA.mkdir(exist_ok=True)
        with ZipFile(ARQUIVO) as pacote:
            for nome in {(CORPUS_DATADO, *MODULOS)!r}:
                with pacote.open(nome) as origem, (ENTRADA / nome).open("wb") as destino:
                    copyfileobj(origem, destino)
        sys.path.insert(0, str(ENTRADA.resolve()))
    """)
    adicionar("code", """
        #@title 3. Descobrir tópicos e montar as curvas
        from evolucao_topicos import executar_base_datada
        from IPython.display import Image, display
        import pandas as pd

        resumo, pacote = executar_base_datada(
            ENTRADA / "corpus_datado.jsonl.gz", SAIDA, CACHE, BATCH_SIZE, TAMANHO_MINIMO
        )
        print("Tópicos encontrados:", resumo["topicos_encontrados"])
        print(f"Ruído (HDBSCAN): {resumo['sem_topico']:,} registros ({resumo['percentual_ruido']:.2f}%)")
        tabela = pd.read_csv(SAIDA / "topicos.csv", sep=";")
        display(tabela[["topico", "rotulo", "registros", "percentual", "termos"]])
        display(Image(filename=str(SAIDA / "topicos_no_tempo.png")))
        display(Image(filename=str(SAIDA / "ruido_no_tempo.png")))
    """)
    adicionar("code", """
        #@title 4. Baixar os resultados
        print(f"Resultados disponíveis em {pacote}")
        if BAIXAR:
            from google.colab import files
            files.download(str(pacote))
    """)
    notebook = {"cells": celulas, "nbformat": 4, "nbformat_minor": 5,
                "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"},
                             "language_info": {"name": "python"}, "colab": {"provenance": []},
                             "accelerator": "GPU"}}
    NOTEBOOK.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    criar(empacotar())
    print(NOTEBOOK)
    print(DADOS)
