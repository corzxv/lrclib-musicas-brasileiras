"""Gera o notebook e o pacote privado com os dados e o código do experimento."""

import json
from textwrap import dedent
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from preparar_evolucao_topicos import CORPUS, PASTA, ROOT, preparar


MODULOS = (
    "evolucao_topicos.py", "descobrir_topicos.py", "analisar_temas.py", "auditar_base.py",
    "preparar_corpus_topicos.py", "preparar_treino.py", "diagnosticar_selecao.py",
)
DADOS = PASTA / "dados_evolucao_topicos_com_ruido.zip"
NOTEBOOK = ROOT / "Topicos_das_Letras_no_Tempo_Colab.ipynb"


def criar():
    cells = []

    def adicionar(tipo, texto):
        fonte = dedent(texto).strip()
        celula = {"cell_type": tipo, "id": f"topicos-{len(cells):02d}", "metadata": {},
                  "source": fonte.splitlines(keepends=True)}
        if tipo == "code":
            compile(fonte, celula["id"], "exec")
            celula.update(execution_count=None, outputs=[])
        cells.append(celula)

    adicionar("markdown", """
        # Tópicos das letras brasileiras ao longo do tempo

        O piloto agrupou 500 letras e orientou a leitura de 45 exemplos. Este notebook usa as mesmas 500 para descobrir os tópicos e atribui um resultado a cada um dos 137.332 grupos de música e artista da base local. O BERTopic recebe apenas o texto. O ano entra depois, ao montar os gráficos.

        1. Abra este notebook no [Google Colab](https://colab.research.google.com/).
        2. Para rodar o BERTopic, escolha uma GPU em **Ambiente de execução → Alterar tipo de ambiente de execução**. A opção **NMF** é a referência lexical e roda em CPU.
        3. Clique em **Executar tudo**. Quando solicitado, envie **dados_evolucao_topicos_com_ruido.zip**. No fim, baixe o ZIP de resultados.

        As datas disponíveis descrevem a faixa cadastrada no Kaggle ou o lançamento da gravação no MusicBrainz. O gráfico mostra cada fonte em seu painel. As letras sem ano entram na tabela geral. O pacote de entrada tem textos de letras e deve ficar em uma sessão privada.

        [Manual do BERTopic](https://maartengr.github.io/BERTopic/getting_started/quickstart/quickstart.html) · [Perguntas frequentes do Colab](https://research.google.com/colaboratory/faq.html)
    """)
    adicionar("code", """
        #@title 1. Escolher o método e instalar dependências
        from pathlib import Path
        import subprocess
        import sys

        METODO = "bertopic" #@param ["bertopic", "nmf"]
        BAIXAR = True #@param {type:"boolean"}
        CACHE_NO_DRIVE = False #@param {type:"boolean"}
        ARQUIVO = Path("dados_evolucao_topicos_com_ruido.zip")
        ENTRADA = Path("entrada_evolucao")
        SAIDA = Path(f"resultados_evolucao_{METODO}")

        if METODO == "bertopic":
            import torch
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-q",
                                   "bertopic==0.17.4", "transformers<5", "sentence-transformers<6", "matplotlib>=3.8"])
            BATCH_SIZE = 32 if torch.cuda.is_available() else 16
            print("Ambiente:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
            if not torch.cuda.is_available():
                print("Para acelerar a análise completa, escolha GPU ou use a referência NMF nesta célula.")
        else:
            BATCH_SIZE = 16

        CACHE = None
        if METODO == "bertopic" and CACHE_NO_DRIVE:
            from google.colab import drive
            drive.mount("/content/drive")
            CACHE = Path("/content/drive/MyDrive/cache_topicos_evolucao")
    """)
    adicionar("code", f"""
        #@title 2. Carregar a base completa
        from shutil import copyfileobj
        from zipfile import ZipFile

        if not ARQUIVO.is_file():
            from google.colab import files
            files.upload()
        if not ARQUIVO.is_file():
            raise FileNotFoundError(f"Envie {{ARQUIVO.name}} com o nome original.")

        ENTRADA.mkdir(exist_ok=True)
        with ZipFile(ARQUIVO) as pacote:
            for nome in {("corpus_evolucao.jsonl.gz", *MODULOS)!r}:
                with pacote.open(nome) as origem, (ENTRADA / nome).open("wb") as destino:
                    copyfileobj(origem, destino)
        sys.path.insert(0, str(ENTRADA.resolve()))
        print("Base pronta para analisar.")
    """)
    adicionar("markdown", """
        ## Como ler o resultado

        No BERTopic, a tabela mantém o código -1 para as letras que o HDBSCAN deixa fora dos grupos. O ruído aparece em um gráfico próprio e entra no denominador das proporções. Os nomes temáticos dependem da leitura dos exemplos.

        **Kaggle** usa as 15.955 letras do cruzamento auditado, organizadas em cinco períodos de 2000 a 2023. **MusicBrainz** usa as gravações já datadas e apresenta décadas com cobertura desigual. O arquivo por_ano_completo.csv inclui os 36.179 grupos com ano, antes dos critérios usados nos gráficos.
    """)
    adicionar("code", """
        #@title 3. Analisar todas as letras e gerar os gráficos
        from evolucao_topicos import executar
        from IPython.display import Image, display

        resumo, pacote = executar(ENTRADA / "corpus_evolucao.jsonl.gz", SAIDA, METODO, CACHE, BATCH_SIZE)
        print("Grupos processados:", resumo["grupos_base"])
        print("Com ano no catálogo:", resumo["com_ano_consolidado"])
        print("Sem ano no catálogo:", resumo["sem_ano_consolidado"])
        if METODO == "bertopic":
            print("Tópicos encontrados:", resumo["topicos_encontrados"])
            print(f"Ruído (HDBSCAN): {resumo['sem_topico']:,} registros ({resumo['percentual_ruido']:.2f}%)")
        display(Image(filename=str(SAIDA / "topicos_no_tempo.png")))
        if METODO == "bertopic":
            display(Image(filename=str(SAIDA / "ruido_no_tempo.png")))
    """)
    adicionar("code", """
        #@title 4. Baixar tabelas e gráfico
        print(f"Resultados disponíveis em {pacote}")
        if BAIXAR:
            from google.colab import files
            files.download(str(pacote))
    """)
    documento = {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
                 "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                              "language_info": {"name": "python"}, "colab": {"provenance": []},
                              "accelerator": "GPU"}}
    NOTEBOOK.write_text(json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return NOTEBOOK


def empacotar():
    if not CORPUS.is_file():
        preparar()
    temporario = DADOS.with_suffix(".tmp")
    with ZipFile(temporario, "w", compression=ZIP_DEFLATED) as pacote:
        pacote.write(CORPUS, CORPUS.name, compress_type=ZIP_STORED)
        for nome in MODULOS:
            pacote.write(ROOT / nome, nome)
    temporario.replace(DADOS)
    return DADOS


if __name__ == "__main__":
    print(criar())
    print(empacotar())
