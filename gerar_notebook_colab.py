"""Gera o notebook autossuficiente a partir dos scripts versionados."""
import json
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parent


def criar():
    cells = []

    def add(kind, content):
        cell = {"cell_type": kind, "id": f"contexto-{len(cells)+1:02d}", "metadata": {},
                "source": dedent(content).strip().splitlines(keepends=True)}
        if kind == "code":
            compile("".join(cell["source"]), cell["id"], "exec")
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    add("markdown", """
        # Como o vocabulário das letras muda ao longo do tempo?

        Projeto de Redes Neurais. Primeira análise de letras em português, entre 2000 e 2023 segundo o cadastro do Kaggle. Um ano pode corresponder a um relançamento. A última faixa cobre quatro anos.

        **Para executar no Colab**, abra este notebook, escolha um ambiente de execução com CPU e clique em **Executar tudo**. Na célula de entrada, envie o arquivo **dados_colab.zip** quando solicitado. Guarde o ZIP de entrada em armazenamento privado, pois ele contém as letras. É possível compartilhar este notebook e os resultados agregados.

        A análise principal encontra perfis de vocabulário com TF-IDF e fatoração não negativa de matrizes (NMF). Em seguida, compara a presença desses perfis em sertanejo, samba e forró. A última seção inclui o piloto com uma rede MLP como tarefa complementar. Ambas as etapas rodam em CPU.

        [Exemplo de extração de tópicos com NMF](https://scikit-learn.org/stable/auto_examples/applications/plot_topics_extraction_with_nmf_lda.html) · [Perguntas frequentes do Colab](https://research.google.com/colaboratory/faq.html)
    """)
    add("code", """
        from pathlib import Path

        DADOS = Path("dados_colab.zip")
        SAIDA = Path("resultados_contexto")
        SEMENTE = 20261123
        RODAR_REDE = False  # Mude para True para incluir o classificador complementar.
        BAIXAR_RESULTADOS = False  # True abre o download do ZIP de resultados no Colab.

        if not DADOS.is_file():
            try:
                from google.colab import files
            except ImportError as exc:
                raise FileNotFoundError("Coloque dados_colab.zip na pasta de execução.") from exc
            enviados = files.upload()
            if DADOS.name not in enviados:
                raise FileNotFoundError("Envie o arquivo dados_colab.zip com o nome original.")
    """)
    add("markdown", """
        ## 1. Aprender temas com as letras de treino

        O vocabulário e as 12 componentes são aprendidos nas letras de treino. Ano, gênero e artista entram somente nas tabelas de comparação. As mesmas componentes são aplicadas a todas as letras, para que o perfil T01, por exemplo, tenha a mesma definição em todos os períodos. Os termos mais fortes ajudam a nomear provisoriamente cada perfil, que pode misturar assuntos ou refletir marcas recorrentes do repertório.
    """)
    add("code", (ROOT / "analisar_temas.py").read_text(encoding="utf-8"))
    add("code", """
        registros = carregar(DADOS)
        temas, pesos, ajuste = aprender_temas(registros, semente=SEMENTE)
        print(f"Letras na base: {len(registros):,} | letras no ajuste: {ajuste['ajuste']:,}")
        print(f"Sem peso no modelo: {ajuste['sem_peso']} | iterações NMF: {ajuste['iteracoes_nmf']}")
        for tema in temas:
            print(tema["tema"], "·", ", ".join(tema["termos"]))
    """)
    add("markdown", """
        ## 2. Comparar períodos dentro de cada gênero

        Cada célula representa a média das contribuições dos perfis ao texto, em percentual. Primeiro calculamos a média das letras de cada artista na faixa; em seguida damos o mesmo peso a cada artista. A tabela CSV também inclui a média que dá peso igual a cada letra. Percentuais são pesos relativos do modelo, não contagens de músicas sobre um assunto.

        Para verificar a influência da mudança de artistas, a tabela pareada compara apenas quem tem pelo menos três letras no primeiro e no último período do mesmo gênero. O diagnóstico é repetido sem os registros sinalizados na auditoria, mantendo o modelo temático fixo. Os artistas elegíveis podem mudar nesse recorte. Trate essas comparações como descritivas.
    """)
    add("code", """
        import matplotlib.pyplot as plt

        series, pares = salvar_temas(SAIDA, registros, temas, pesos, ajuste)
        fig = grafico_temas(series, temas, SAIDA / "temas_por_periodo.png")
        plt.show()

        nomes = {t["tema"]: ", ".join(t["termos"][:3]) for t in temas}
        for genero in GENEROS:
            for amostra in ("todos", "sem_sinalizacao_auditoria"):
                recorte = [r for r in pares if r["genero"] == genero and r["amostra"] == amostra]
                if recorte:
                    print(f"\\n{genero} · {amostra} · {recorte[0]['artistas_pareados']} artistas em comum")
                    for item in sorted(recorte, key=lambda r: -abs(r["diferenca_media_pp"]))[:3]:
                        print(item["tema"], nomes[item["tema"]], f"{item['diferenca_media_pp']:+.2f} p.p.")
    """)
    add("markdown", """
        ## 3. Rede neural do piloto (opcional)

        A rede MLP recebe a letra e tenta prever o período do cadastro. A comparação com regressão logística e classe mais frequente mede a previsibilidade da época cadastrada. A análise de temas acima aborda diretamente a evolução do vocabulário. Para executar também a rede, configure RODAR_REDE = True na primeira célula e execute tudo.
    """)
    piloto = (ROOT / "treinar_piloto.py").read_text(encoding="utf-8")
    piloto = piloto.split('if __name__ == "__main__":', 1)[0]
    piloto = piloto.replace("from auditar_base import LABELS", "").replace("ROOT = Path(__file__).resolve().parent", "")
    add("code", piloto)
    add("code", """
        if RODAR_REDE:
            from tempfile import TemporaryDirectory

            with TemporaryDirectory() as temporaria, ZipFile(DADOS) as pacote:
                pasta = Path(temporaria)
                for nome in ARQUIVOS:
                    (pasta / nome).write_bytes(pacote.read(nome))
                with threadpool_limits(limits=2):
                    treinar(pasta, SAIDA / "piloto_rede", SEMENTE)
    """)
    add("markdown", """
        ## 4. Salvar os resultados

        O ZIP contém o gráfico, a lista de palavras dos perfis, as tabelas por gênero e período e a comparação de artistas em comum. Para baixar, marque BAIXAR_RESULTADOS = True na primeira célula antes de executar. O ZIP de entrada com as letras fica separado. Os arquivos do Colab podem desaparecer quando a sessão termina.
    """)
    add("code", """
        from zipfile import ZIP_DEFLATED

        pacote_resultados = SAIDA / "analise_temas.zip"
        nomes_saida = ["temas.csv", "temas_por_genero_periodo.csv", "mesmos_artistas_inicio_fim.csv",
                       "resumo_temas.json", "temas_por_periodo.png"]
        with ZipFile(pacote_resultados, "w", compression=ZIP_DEFLATED) as pacote:
            for nome in nomes_saida:
                arquivo = SAIDA / nome
                if arquivo.exists():
                    pacote.write(arquivo, arcname=nome)
            if RODAR_REDE:
                pacote.write(SAIDA / "piloto_rede/metricas.json", arcname="piloto_rede/metricas.json")
        print(f"Resultados para compartilhar: {pacote_resultados}")
        if BAIXAR_RESULTADOS:
            from google.colab import files
            files.download(str(pacote_resultados))
    """)
    notebook = {
        "cells": cells, "nbformat": 4, "nbformat_minor": 5,
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}, "colab": {"provenance": []}},
    }
    path = ROOT / "Evolucao_das_letras_Colab.ipynb"
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    criar()
