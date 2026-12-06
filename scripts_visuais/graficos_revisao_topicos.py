import csv
import json
from collections import defaultdict
from math import ceil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator


ROOT = Path(__file__).resolve().parents[1]
TMP = Path(__file__).with_name("relatorio")
BASE = ROOT / "resultados_topicos" / "revisao_metodologica"
AZUL = "#224C97"
CINZA = "#758592"
TINTA = "#152736"
GRADE = "#D8E1E6"


def ler(path):
    with path.open(encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def montar_mapa(destino):
    amostra = ler(destino / "mapa_amostra.csv")
    fig, ax = plt.subplots(figsize=(8.4, 5.62))
    fig.subplots_adjust(left=.115, right=.98, top=.88, bottom=.115)
    for ruido, cor, nome in [(False, AZUL, "Em um dos grupos"), (True, CINZA, "Ruído · código −1")]:
        xy = [(float(r["umap_1"]), float(r["umap_2"])) for r in amostra if (r["topico"] == "-1") == ruido]
        x, y = zip(*xy, strict=True)
        ax.scatter(x, y, label=nome, color=cor, s=14 if ruido else 12, alpha=.72 if ruido else .6,
                   marker="x" if ruido else "o", linewidths=.9 if ruido else 0)
    ax.grid(color=GRADE, linewidth=.65)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=TINTA)
    ax.set(xlabel="Coordenada 1 do UMAP", ylabel="Coordenada 2 do UMAP")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.055), ncol=2, frameon=False, borderaxespad=0)
    fig.savefig(TMP / "revisao_mapa.png", dpi=160)
    plt.close(fig)


def montar_curvas(destino, revisao):
    linhas = ler(destino / "por_decada.csv")
    contagens = defaultdict(dict)
    for r in linhas:
        contagens[int(r["topico"])][int(r["inicio"])] = float(r["percentual"])
    nomes = {t["id"]: t["rotulo"] for t in revisao["topicos"]}
    nomes[-1] = "Ruído"
    grupos = revisao["curvas"]
    n_linhas = ceil(len(grupos) / 2)
    fig, eixos = plt.subplots(n_linhas, 2, figsize=(8.4, revisao["altura_grafico"] / 60), squeeze=False)
    fig.subplots_adjust(left=.09, right=.97, top=.95, bottom=.09, wspace=.33, hspace=.79)
    for t, ax in zip(grupos, eixos.flat):
        inicio = sorted(contagens[t])
        serie = [contagens[t][ano] for ano in inicio]
        cor = CINZA if t == -1 else AZUL
        ax.plot(inicio, serie, color=cor, linewidth=1.9, marker="o", markersize=3.5)
        ax.set_title(nomes[t], loc="left", fontsize=10.4, color=TINTA, weight="bold", pad=7)
        ax.set_ylim(bottom=-.025 * max(serie), top=1.31 * max(serie))
        ax.set_xlim(1967, 2023)
        ax.set_xticks(inicio, [str(ano) if ano < 2020 else "2020–26" for ano in inicio])
        ax.yaxis.set_major_locator(MaxNLocator(nbins=3, min_n_ticks=3))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}".replace(".", ",") + "%"))
        ax.tick_params(axis="both", length=0, labelsize=8, colors=TINTA)
        ax.grid(axis="y", color=GRADE, linewidth=.65)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
    for ax in list(eixos.flat)[len(grupos):]:
        ax.set_axis_off()
    fig.savefig(TMP / "revisao_curvas.png", dpi=200)
    plt.close(fig)


def main():
    revisao = json.loads((TMP / "revisao_topicos_leitura.json").read_text(encoding="utf-8"))
    destino = BASE / revisao["configuracao"]
    montar_mapa(BASE / revisao["config_exploratoria"])
    montar_curvas(destino, revisao)


if __name__ == "__main__":
    main()
