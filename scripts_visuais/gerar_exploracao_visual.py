import csv
import json
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
REV = ROOT / "resultados_topicos/revisao_metodologica"
OUT = ROOT / "resultados_topicos/exploracao_visual"
PASTA_MAPAS = OUT / "mapas"
PASTA_MAPAS.mkdir(exist_ok=True)
ROTULOS = json.loads((ROOT / "scripts_visuais/casos_exploracao.json").read_text(encoding="utf-8"))
MODOS = {"integral": "integral_revisado", "exploratorio": "umap_loreane"}
NOMES_MODO = {"integral": "Análise integral revisada", "exploratorio": "Ensaio com trechos limpos"}
ANOS = [1970, 1980, 1990, 2000, 2010, 2020]
FAIXAS = ["1970–79", "1980–89", "1990–99", "2000–09", "2010–19", "2020–26"]
PAPEL, TINTA, SEC, GRADE = "#F6F5F0", "#193047", "#495C69", "#D9DFE0"
AZUL, VERDE, TIJOLO = "#2D4BBC", "#087976", "#AF502D"


def ler(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def numero(x, casas=0):
    return f"{x:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def pct(x):
    return f"{numero(x,2)}%"


def titulo(fig, secao, manchete, subtitulo):
    fig.text(.071, .940, secao, color=SEC, fontsize=10, weight="bold")
    fig.text(.071, .875, manchete, color=TINTA, fontsize=26, weight="bold")
    fig.text(.071, .819, subtitulo, color=SEC, fontsize=11)


def eixo(ax):
    ax.set_facecolor(PAPEL)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=7, labelcolor=SEC)
    ax.set_axisbelow(True)


def carregar():
    dados = {}
    for modo, pasta in MODOS.items():
        tabela = ler(REV / pasta / "por_decada.csv")
        origens = ler(REV / pasta / "por_decada_fonte.csv")
        textos = ler(REV / pasta / "por_decada_textos.csv")
        pontos = ler(OUT / f"mapa_{modo}.csv")
        quadro = {}
        for codigo, (nome, descricao, exemplos) in ROTULOS[modo].items():
            linhas = [r for r in tabela if r["topico"] == codigo]
            serie = [(int(r["inicio"]), float(r["percentual"]), int(r["registros"]), int(r["total"])) for r in linhas]
            bases = {"MusicBrainz": [], "Por texto distinto": []}
            for r in origens:
                if r["topico"] == codigo and r["fonte"].startswith("musicbrainz"):
                    bases["MusicBrainz"].append((int(r["inicio"]), float(r["percentual"]), int(r["registros"]), int(r["total"])))
            for r in textos:
                if r["topico"] == codigo:
                    bases["Por texto distinto"].append((int(r["inicio"]), float(r["percentual"]), int(r["textos"]), int(r["total"])))
            assert [r[0] for r in serie] == ANOS and sum(r[3] for r in serie) == 34528
            quadro[codigo] = {"nome": nome, "descricao": descricao, "exemplos": exemplos, "serie": serie, "bases": bases}
        dados[modo] = {"nome": NOMES_MODO[modo], "quadros": quadro, "pontos": pontos}
    return dados


def arrumar_frames(figuras, caminho, tempo):
    frames = []
    for fig in figuras:
        with BytesIO() as buffer:
            fig.savefig(buffer, format="png", dpi=90)
            buffer.seek(0)
            with Image.open(buffer) as im:
                frames.append(im.convert("RGB").quantize(colors=128))
        plt.close(fig)
    frames[0].save(caminho, save_all=True, append_images=frames[1:], duration=[tempo] * (len(frames) - 1) + [3300],
                   loop=0, disposal=2, optimize=False)


def figura_mapa(modo, info, grupo):
    pontos = info["pontos"]
    escolhido = info["quadros"][grupo]
    fig, ax = plt.subplots(figsize=(12, 7), facecolor=PAPEL)
    fig.subplots_adjust(left=.097, right=.94, top=.735, bottom=.145)
    qtd = sum(r["topico"] == grupo for r in pontos)
    titulo(fig, "MAPA DOS TÓPICOS  /  1970–2026", escolhido["nome"],
           f"{info['nome']}   ·   {numero(qtd)} letras em destaque na amostra")
    eixo(ax)
    ax.grid(color=GRADE, linewidth=.6)
    for status, cor, marcador, tamanho, alpha in [("contexto", "#84929D", "o", 15, .22),
                                                ("ruído", "#657784", "x", 18, .32),
                                                ("seleção", AZUL if modo == "integral" else VERDE, "o", 30, .82)]:
        subset = [r for r in pontos if ("seleção" if r["topico"] == grupo else "ruído" if r["topico"] == "-1" else "contexto") == status]
        if subset:
            ax.scatter([float(r["x"]) for r in subset], [float(r["y"]) for r in subset],
                       color=cor, marker=marcador, s=tamanho, alpha=alpha, linewidths=.9 if marcador == "x" else 0)
    ax.set_xlabel("UMAP 1", color=SEC)
    ax.set_ylabel("UMAP 2", color=SEC)
    fig.text(.071, .055, "Cada ponto é uma letra distinta da amostra. A projeção em 2D aproxima a semelhança dos vetores E5.",
             color=SEC, fontsize=9.6)
    fig.text(.071, .030, "Pontos em destaque pertencem ao grupo. Marcas cinza em cruz indicam ruído quando outro grupo está em foco.",
             color=SEC, fontsize=9.6)
    return fig


def mapas(dados):
    def figuras():
        for modo, info in dados.items():
            for grupo in info["quadros"]:
                fig = figura_mapa(modo, info, grupo)
                sufixo = "ruido" if grupo == "-1" else f"topico_{grupo}"
                fig.savefig(PASTA_MAPAS / f"{modo}_{sufixo}.png", dpi=130)
                yield fig
    arrumar_frames(figuras(), OUT / "mapas_dos_topicos.gif", 1650)


def casos_tempo(dados):
    grupos = dados["exploratorio"]["quadros"]
    def figuras():
        for i, faixa in enumerate(FAIXAS):
            fig, ax = plt.subplots(figsize=(12, 7), facecolor=PAPEL)
            fig.subplots_adjust(left=.10, right=.94, top=.736, bottom=.155)
            titulo(fig, "EVOLUÇÃO  /  ENSAIO COM TRECHOS", "Dança, festa e imagens da natureza",
                   f"Participação nas letras do recorte    ·    {faixa}    ·    {numero(grupos['5']['serie'][i][3])} registros na faixa")
            eixo(ax)
            ax.grid(axis="y", color=GRADE)
            ax.set_ylim(-.13, 5.45)
            pos = np.arange(len(ANOS))
            ax.set_xticks(pos, FAIXAS)
            ax.set_xlim(-.27, 5.37)
            ax.set_yticks([0, 1, 2, 3, 4, 5], [f"{n}%" for n in range(6)])
            for codigo, cor, marcador, outro in [("5", VERDE, "o", "4"), ("4", AZUL, "s", "5")]:
                serie = [r[1] for r in grupos[codigo]["serie"]]
                ax.plot(pos[:i + 1], serie[:i + 1], color=cor, linewidth=2.8, marker=marcador, markersize=6, label=grupos[codigo]["nome"])
                deslocamento = 15 if serie[i] >= grupos[outro]["serie"][i][1] else -15
                ax.annotate(pct(serie[i]), (i, serie[i]), xytext=(0, deslocamento), textcoords="offset points",
                            color=cor, weight="bold", ha="center", va="center", fontsize=11)
            ax.legend(loc="upper center", frameon=False, ncols=2, fontsize=11, labelcolor=TINTA)
            fig.text(.071, .052, "Ensaio de descoberta com até cinco versos por letra e 78,91% de ruído. O denominador inclui todos os registros da faixa.",
                     color=SEC, fontsize=9.5)
            if i == len(FAIXAS) - 1:
                fig.savefig(OUT / "danca_e_paisagens.png", dpi=150)
            yield fig
    arrumar_frames(figuras(), OUT / "danca_e_paisagens.gif", 1450)


def mudancas(dados):
    itens = [(r["nome"], r["serie"][-1][1] - r["serie"][0][1]) for codigo, r in dados["exploratorio"]["quadros"].items() if codigo != "-1"]
    itens.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(12, 7), facecolor=PAPEL)
    fig.subplots_adjust(left=.29, right=.939, top=.73, bottom=.145)
    titulo(fig, "ENSAIO COM TRECHOS  /  1970–2026", "Cinco grupos sobem e cinco recuam", "Mudança de participação entre 1970–1979 e 2020–2026")
    eixo(ax)
    ax.grid(axis="x", color=GRADE)
    valores = [v for _, v in itens]
    ax.axvline(0, color=SEC, linewidth=.85)
    ax.barh(range(len(itens)), valores, color=[VERDE if v >= 0 else TIJOLO for v in valores], height=.55)
    ax.set_yticks(range(len(itens)), [nome for nome, _ in itens])
    ax.set_xlim(-4.04, 3.87)
    for y, v in enumerate(valores):
        ax.annotate(f"{'+' if v>=0 else '−'}{numero(abs(v),2)}", (v,y), xytext=(6 if v>=0 else -6,0),
                    textcoords="offset points", va="center", ha="left" if v>=0 else "right", color=TINTA, fontsize=10)
    ax.set_xlabel("Pontos percentuais", color=SEC)
    fig.text(.071, .055, "Mostra a diferença entre as duas pontas da série. Os 10 grupos são hipóteses do ensaio, com 78,91% de ruído.", color=SEC, fontsize=9.5)
    fig.savefig(OUT / "mudancas_no_ensaio.png", dpi=150)
    plt.close(fig)


def figura_triagem():
    linhas = ler(OUT / "triagem_por_decada.csv")
    revisoes = ler(OUT / "leitura_triagem.csv")
    fig, eixos = plt.subplots(1, 3, figsize=(13, 6.1), facecolor=PAPEL)
    fig.subplots_adjust(left=.082, right=.965, top=.72, bottom=.24, wspace=.40)
    titulo(fig, "LEITURA DAS LETRAS  /  TRIAGEM", "Criminalidade, violência e conteúdo sexual", "Percentual de registros com expressões selecionadas em cada faixa")
    for ax, cat in zip(eixos, ["Criminalidade", "Violência", "Conteúdo sexual"], strict=True):
        eixo(ax)
        ax.grid(axis="y", color=GRADE)
        ax.set_title(cat, loc="left", fontsize=14, weight="bold", color=TINTA, pad=9)
        for fonte, cor, linestyle in [("Consolidada", AZUL, "-"), ("MusicBrainz", VERDE, "--")]:
            serie = [float(r["percentual"]) for r in linhas if r["fonte"] == fonte and r["categoria"] == cat]
            ax.plot(ANOS, serie, color=cor, linestyle=linestyle, marker="o", markersize=4, lw=2, label=fonte)
        ax.set_xticks([1970, 1990, 2010, 2020], ["1970", "1990", "2010", "2020–26"])
        ax.set_ylim(0)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x,_: numero(x,1)+"%"))
        fracoes = []
        for d in ("1970", "2020"):
            r = [r for r in revisoes if r["categoria"] == cat and r["decada"] == d]
            fracoes.append(f"{sum(x['decisao']=='referencia_contextual' for x in r)}/{len(r)}")
        ax.text(0,-.27, f"Referências identificadas na amostra\n1970–79  {fracoes[0]}    ·    2020–26  {fracoes[1]}", transform=ax.transAxes,
                color=SEC, fontsize=9.5, linespacing=1.5)
    h,l = eixos[0].get_legend_handles_labels()
    fig.legend(h,l,loc="upper right",bbox_to_anchor=(.969,.808),frameon=False,ncols=2,fontsize=9.6,labelcolor=TINTA)
    fig.text(.071, .047, "As curvas medem ocorrências de um vocabulário escolhido. Gírias, metáforas, versões e expressões de outras épocas afetam a busca.", color=SEC, fontsize=9.5)
    fig.savefig(OUT / "triagem_de_assuntos.png", dpi=150)
    plt.close(fig)


def main():
    dados = carregar()
    (OUT / "dados_visuais.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mapas(dados)
    casos_tempo(dados)
    mudancas(dados)
    figura_triagem()


if __name__ == "__main__":
    main()
