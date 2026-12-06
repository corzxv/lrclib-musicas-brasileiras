"""Gera os visuais do BERTopic a partir dos resultados já exportados pelo Colab."""

import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image


ROOT = Path(__file__).resolve().parent
COLAB = ROOT / "resultados_topicos" / "colab"
RESULTADOS = COLAB / "bertopic_datadas"
SAIDA = ROOT / "resultados_topicos" / "panorama_geral"
CONSOLIDADA = "Base datada consolidada"
INICIO_RECORTE = 1970
MUSICBRAINZ = "musicbrainz_lancamento_gravacao"
KAGGLE_PRIORITARIO = "kaggle_ano_informado"

# Rótulos de leitura e IDs da execução original, na ordem dos painéis.
GRUPOS = {
    0: ("Vocabulário afetivo", "Grupo amplo", "#2849AC", "o"),
    1: ("Fé e louvor", "Fé cristã e oração", "#7B459E", "s"),
    2: ("Afetos e memória", "Inclui versões de Meu Primeiro Amor", "#00746C", "^"),
    4: ("Paz e amor", "Grupo misto · inclui versões de A Paz", "#A04475", "v"),
    5: ("Estrada e saudade", "Caminhoneiros, boiadeiros e viagem", "#855508", "P"),
    6: ("Futebol e torcida", "Inclui medleys e versões", "#286B2C", "d"),
    3: ("Mastruz com Leite", "Marca de intérprete", "#B3442E", "X"),
    -1: ("Ruído", "Letras fora dos grupos", "#59646F", "x"),
}

PAPEL = "#F7F6F2"
TEXTO = "#172739"
SECUNDARIO = "#485B6A"
GRADE = "#D7DFE1"


def linhas(path):
    with path.open(encoding="utf-8-sig", newline="") as csv_file:
        return list(csv.DictReader(csv_file, delimiter=";"))


def nome_grupo(topico):
    nome, detalhe, _, _ = GRUPOS[topico]
    return f"{nome} ({detalhe.lower()})" if topico in (0, 3, 4) else nome


def numero(valor):
    return f"{valor:,}".replace(",", ".")


def porcentagem(valor, casas=2):
    return f"{valor:.{casas}f}".replace(".", ",") + "%"


def faixa_decada(ano, primeiro, ultimo):
    decada = ano // 10 * 10
    return f"{max(decada, primeiro)}-{min(decada + 9, ultimo)}"


def preparar_series(atribuicoes):
    contagens = defaultdict(Counter)
    denominadores = {}
    for linha in linhas(RESULTADOS / "por_periodo.csv"):
        chave = (linha["fonte"], linha["intervalo"])
        contagens[chave][int(linha["topico"])] = int(linha["letras"])
        denominadores[chave] = int(linha["denominador"])

    anos = linhas(RESULTADOS / "por_ano_completo.csv")
    primeiro = min(int(linha["intervalo"]) for linha in anos)
    ultimo = max(int(linha["intervalo"]) for linha in anos)
    totais = Counter(int(linha["topico"]) for linha in atribuicoes.values())
    por_decada = Counter()
    for linha in anos:
        ano = int(linha["intervalo"])
        faixa = faixa_decada(ano, primeiro, ultimo)
        quantidade = int(linha["letras"])
        topico = int(linha["topico"])
        contagens[(CONSOLIDADA, faixa)][topico] += quantidade
        por_decada[topico] += quantidade

    if por_decada != totais or set(totais) != set(GRUPOS):
        raise ValueError("As décadas e as atribuições precisam cobrir os mesmos registros e grupos.")
    for chave, contagem in contagens.items():
        total = sum(contagem.values())
        if chave[0] == CONSOLIDADA:
            denominadores[chave] = total
        if total != denominadores[chave] or total <= 0 or set(contagem) != set(GRUPOS):
            raise ValueError(f"Denominador ou grupos inconsistentes em {chave}.")
    return contagens, denominadores


def auditar_cobertura(atribuicoes):
    anos = [int(linha["ano"]) for linha in atribuicoes.values()]
    primeiro, ultimo = min(anos), max(anos)
    recorte = f"{INICIO_RECORTE}-{ultimo}"
    historico = f"{primeiro}-{INICIO_RECORTE - 1}"
    contagens = defaultdict(Counter)
    artistas = defaultdict(Counter)
    textos = defaultdict(set)
    vistos = set()
    with gzip.open(COLAB / "corpus_evolucao.jsonl.gz", "rt", encoding="utf-8") as arquivo:
        for linha in arquivo:
            registro = json.loads(linha)
            musica_id = registro["musica_id"]
            ano = registro["ano"]
            fonte = registro["fonte_ano"]
            atribuicao = atribuicoes.get(musica_id)
            if musica_id in vistos or bool(ano) != bool(atribuicao):
                raise ValueError(f"Inconsistência de ID ou ano no corpus: {musica_id}.")
            vistos.add(musica_id)
            letra = registro["letra"]
            texto_id = hashlib.sha256(letra.encode("utf-8")).digest() if letra else None
            if atribuicao:
                if int(atribuicao["ano"]) != ano or atribuicao["fonte_ano"] != fonte or not texto_id:
                    raise ValueError(f"Atribuição incompatível com o corpus: {musica_id}.")
                topico = int(atribuicao["topico"])
                faixas = ("Base inteira", "Com ano", recorte if ano >= INICIO_RECORTE else historico,
                          faixa_decada(ano, primeiro, ultimo))
            else:
                topico = None
                faixas = ("Base inteira", "Sem ano")
            for faixa in faixas:
                contagens[faixa]["registros"] += 1
                artistas[faixa][registro["artista"]] += 1
                if texto_id:
                    textos[faixa].add(texto_id)
                if topico is not None:
                    contagens[faixa][fonte] += 1
                    contagens[faixa]["ruido" if topico == -1 else "agrupados"] += 1

    if not atribuicoes.keys() <= vistos:
        raise ValueError("O corpus está incompleto em relação às atribuições.")
    resumo = {}
    for faixa, contagem in contagens.items():
        n = contagem["registros"]
        com_topico = contagem["agrupados"] + contagem["ruido"]
        resumo[faixa] = {
            "registros": n,
            "textos_distintos": len(textos[faixa]),
            "artistas": len(artistas[faixa]),
            "registros_artista_mais_frequente": artistas[faixa].most_common(1)[0][1],
            "musicbrainz_prioritario": contagem[MUSICBRAINZ],
            "kaggle_prioritario": contagem[KAGGLE_PRIORITARIO],
            "agrupados": contagem["agrupados"] if com_topico else None,
            "ruido": contagem["ruido"] if com_topico else None,
            "registros_sem_atribuicao_neste_ajuste": n - com_topico,
        }
    ordem = ["Base inteira", "Sem ano", "Com ano", historico, recorte,
             *sorted(faixa for faixa in resumo if faixa[:4].isdigit() and faixa not in (historico, recorte))]
    with (SAIDA / "cobertura_por_periodo.csv").open("w", newline="", encoding="utf-8-sig") as arquivo:
        writer = csv.DictWriter(arquivo, fieldnames=["recorte", *resumo["Base inteira"]], delimiter=";")
        writer.writeheader()
        for faixa in ordem:
            writer.writerow({"recorte": faixa, **resumo[faixa]})
    return resumo, recorte, historico


def grafico_cobertura(resumo, recorte, historico, faixas):
    fig, ax = plt.subplots(figsize=(13, 7.2), facecolor=PAPEL)
    fig.subplots_adjust(left=.17, right=.89, top=.64, bottom=.175)
    fig.text(.083, .943, "LETRAS BRASILEIRAS  /  COBERTURA", color=SECUNDARIO, fontsize=11, weight="bold")
    fig.text(.083, .868, "Quantas músicas entram na linha do tempo?", color=TEXTO, fontsize=26, weight="bold")
    for x, faixa, legenda in [(.083, "Base inteira", "registros na base local do LRCLIB"),
                              (.402, "Com ano", "registros datados desde " + historico[:4]),
                              (.714, recorte, "registros no recorte " + recorte.replace("-", "–"))]:
        fig.text(x, .779, numero(resumo[faixa]["registros"]), fontsize=24, color=TEXTO, weight="bold")
        fig.text(x, .735, legenda, fontsize=11, color=SECUNDARIO)

    posicoes = list(range(len(faixas)))
    agrupados = [resumo[faixa]["agrupados"] for faixa in faixas]
    ruido = [resumo[faixa]["ruido"] for faixa in faixas]
    ax.set_facecolor(PAPEL)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRADE, linewidth=.7)
    ax.spines[:].set_visible(False)
    ax.barh(posicoes, agrupados, height=.57, color="#2849AC", label="Em um dos sete grupos")
    ax.barh(posicoes, ruido, left=agrupados, height=.57, color="#CBD2DA", label="Ruído (fora dos grupos)")
    ax.set_yticks(posicoes, [faixa.replace("-", "–") for faixa in faixas])
    ax.invert_yaxis()
    ax.set_xlim(0, max(resumo[faixa]["registros"] for faixa in faixas) * 1.19)
    ticks = range(0, max(resumo[faixa]["registros"] for faixa in faixas) + 1, 2000)
    ax.set_xticks(ticks, [numero(n) for n in ticks])
    ax.tick_params(length=0, pad=8, colors=SECUNDARIO, labelsize=11)
    for posicao, faixa in enumerate(faixas):
        total = resumo[faixa]["registros"]
        taxa_ruido = 100 * ruido[posicao] / total
        ax.annotate(f"{numero(total)}  ·  {porcentagem(taxa_ruido, 1)} de ruído", (total, posicao),
                    xytext=(9, 0), textcoords="offset points", va="center", color=TEXTO, fontsize=10)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.04), ncol=2, frameon=False, labelcolor=TEXTO, fontsize=11)
    fig.text(.083, .069, f"{numero(resumo['Sem ano']['registros'])} registros têm letra e estão sem ano. "
             f"Outros {numero(resumo[historico]['registros'])} registros datados são anteriores a {INICIO_RECORTE}.",
             color=SECUNDARIO, fontsize=11)
    fig.text(.083, .035, "O ano se refere à gravação ou ao catálogo. A última faixa vai até 2026.",
             color=SECUNDARIO, fontsize=11)
    fig.savefig(SAIDA / "cobertura_da_base.png", dpi=160)
    plt.close(fig)


def exportar_tabela(contagens, denominadores):
    with (SAIDA / "topicos_por_periodo.csv").open("w", newline="", encoding="utf-8-sig") as arquivo:
        writer = csv.writer(arquivo, delimiter=";")
        writer.writerow(["fonte", "periodo", "topico", "grupo", "registros", "denominador", "percentual"])
        for chave, contagem in sorted(contagens.items()):
            total = denominadores[chave]
            for topico in GRUPOS:
                writer.writerow([*chave, topico, nome_grupo(topico), contagem[topico], total,
                                 f"{100 * contagem[topico] / total:.6f}"])


def exportar_comparacao_por_artista():
    faixas = [(2000, 2004), (2020, 2023)]
    por_faixa = [defaultdict(Counter) for _ in faixas]
    for linha in linhas(RESULTADOS / "atribuicoes.csv"):
        if not linha["ano_kaggle_auditado"]:
            continue
        ano = int(linha["ano_kaggle_auditado"])
        for (inicio, fim), por_artista in zip(faixas, por_faixa, strict=True):
            if inicio <= ano <= fim:
                por_artista[linha["artista"]][int(linha["topico"])] += 1

    primeiros, ultimos = por_faixa
    artistas_comuns = sorted(
        artista for artista in primeiros.keys() & ultimos.keys()
        if sum(primeiros[artista].values()) >= 3 and sum(ultimos[artista].values()) >= 3
    )
    if not artistas_comuns:
        raise ValueError("Nenhum artista com registros suficientes nas duas faixas do Kaggle.")

    with (SAIDA / "topicos_mesmos_artistas.csv").open("w", newline="", encoding="utf-8-sig") as arquivo:
        writer = csv.writer(arquivo, delimiter=";")
        writer.writerow(["periodo", "topico", "grupo", "artistas_comuns", "registros_dos_artistas_comuns",
                         "percentual_todos_os_registros", "percentual_medio_mesmos_artistas"])
        for (inicio, fim), por_artista in zip(faixas, por_faixa, strict=True):
            total = sum(sum(contagem.values()) for contagem in por_artista.values())
            total_artistas_comuns = sum(sum(por_artista[artista].values()) for artista in artistas_comuns)
            for topico in GRUPOS:
                taxa_agregada = sum(contagem[topico] for contagem in por_artista.values()) / total
                taxa_media = sum(por_artista[artista][topico] / sum(por_artista[artista].values())
                                 for artista in artistas_comuns) / len(artistas_comuns)
                writer.writerow([f"{inicio}-{fim}", topico, nome_grupo(topico), len(artistas_comuns),
                                 total_artistas_comuns, f"{100 * taxa_agregada:.6f}", f"{100 * taxa_media:.6f}"])


def grafico_series(chaves, contagens, denominadores, ate=None):
    faixas = [chave[1] for chave in chaves]
    midpoints = [sum(map(int, faixa.split("-"))) / 2 for faixa in faixas]
    if ate is None:
        ate = len(chaves) - 1
    quantidade_fonte = numero(sum(denominadores[chave] for chave in chaves))
    fig, axes = plt.subplots(4, 2, figsize=(13, 12.5), facecolor=PAPEL)
    fig.subplots_adjust(left=.085, right=.959, top=.744, bottom=.105, hspace=.89, wspace=.29)
    fig.text(.085, .950, "LETRAS BRASILEIRAS  /  BERTOPIC", color=SECUNDARIO, fontsize=11, weight="bold")
    fig.text(.085, .905, "O que aparece nas letras ao longo do tempo", color=TEXTO, fontsize=28, weight="bold")
    fig.text(.085, .870, "Participação dos sete grupos e do ruído por faixa de ano", color=SECUNDARIO, fontsize=14)
    primeiro = faixas[0].split("-")[0]
    ultimo = faixas[-1].split("-")[1]
    fig.text(.085, .835, f"Recorte principal  ·  {primeiro}–{ultimo}  ·  {quantidade_fonte} registros",
             color=TEXTO, fontsize=13, weight="bold")
    periodo = faixas[ate].replace("-", "–")
    fig.text(.085, .809, f"Faixa em destaque  {periodo}   |   {numero(denominadores[chaves[ate]])} registros na faixa",
             color=SECUNDARIO, fontsize=10)

    for ax, (topico, (nome, detalhe, cor, marcador)) in zip(axes.flat, GRUPOS.items(), strict=True):
        taxas = [100 * contagens[chave][topico] / denominadores[chave] for chave in chaves]
        ax.set_facecolor(PAPEL)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRADE, linewidth=.65)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRADE)
        ax.tick_params(axis="both", which="both", length=0, pad=6, colors=SECUNDARIO, labelsize=9)
        ax.text(0, 1.28, nome, transform=ax.transAxes, color=TEXTO, fontsize=13, weight="bold")
        ax.text(0, 1.10, detalhe, transform=ax.transAxes, color=SECUNDARIO, fontsize=9)
        ax.text(1, 1.28, porcentagem(taxas[ate]), ha="right", transform=ax.transAxes, color=cor, fontsize=13, weight="bold")
        ax.axvspan(midpoints[ate] - 2.5, midpoints[ate] + 2.5, color=GRADE, alpha=.52, linewidth=0)
        ax.plot(midpoints[:ate + 1], taxas[:ate + 1], color=cor,
                linestyle="--" if topico in (3, -1) else "-", marker=marcador, linewidth=2, markersize=5)
        ax.set_xlim(midpoints[0] - 3.1, midpoints[-1] + 3.1)
        teto = max(taxas) or 1
        passo = next(passo for passo in (.05, .1, .25, .5, 1, 2, 5, 10, 20, 25, 50) if passo * 3 >= teto)
        ax.set_ylim(-passo * .20, passo * 3.4)
        casas = 2 if passo in (.05, .25) else int(passo < 1)
        ticks = [passo * multiplicador for multiplicador in range(4)]
        ax.set_yticks(ticks, [porcentagem(tick, casas) for tick in ticks])
        ax.set_xticks(midpoints, [faixa.replace("-", "–") for faixa in faixas])

    fig.text(.085, .052, "Cada painel tem sua própria escala vertical. O ruído entra no denominador de todos os períodos.", color=SECUNDARIO, fontsize=10)
    fig.text(.085, .032, "O ano usa MusicBrainz quando disponível e Kaggle nos demais casos. A cobertura dos catálogos varia no tempo.",
             color=SECUNDARIO, fontsize=10)
    return fig


def salvar_serie_animada(chaves, contagens, denominadores):
    frames = []
    for indice in range(len(chaves)):
        fig = grafico_series(chaves, contagens, denominadores, ate=indice)
        with BytesIO() as buffer:
            fig.savefig(buffer, format="png", dpi=95)
            buffer.seek(0)
            with Image.open(buffer) as frame:
                frames.append(frame.convert("RGB").quantize(colors=128))
        plt.close(fig)
    tempos = [1400] * (len(frames) - 1) + [3300]
    frames[0].save(SAIDA / "evolucao_todos_os_grupos.gif", save_all=True, append_images=frames[1:],
                   duration=tempos, loop=0, disposal=2, optimize=False)


def mapa_neural():
    pontos = defaultdict(list)
    for linha in linhas(SAIDA / "mapa_todos_os_grupos.csv"):
        pontos[int(linha["topico"])].append((float(linha["umap1"]), float(linha["umap2"])))
    if set(pontos) != set(GRUPOS):
        raise ValueError("O mapa precisa incluir todos os grupos e o ruído.")

    fig = plt.figure(figsize=(13, 8), facecolor=PAPEL)
    fig.text(.084, .938, "LETRAS BRASILEIRAS  /  EMBEDDINGS", color=SECUNDARIO, fontsize=11, weight="bold")
    fig.text(.084, .865, "Mapa de semelhanças entre letras", color=TEXTO, fontsize=28, weight="bold")
    amostra = sum(map(len, pontos.values()))
    fig.text(.084, .821, f"Projeção UMAP de {amostra} textos, com a atribuição original do BERTopic", color=SECUNDARIO, fontsize=14)
    ax = fig.add_axes([.085, .141, .613, .609], facecolor=PAPEL)
    ax.set_axisbelow(True)
    ax.grid(color=GRADE, linewidth=.6)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=7, colors=SECUNDARIO, labelsize=9)
    ax.set(xlabel="UMAP 1", ylabel="UMAP 2")
    ax.xaxis.label.set_color(SECUNDARIO)
    ax.yaxis.label.set_color(SECUNDARIO)
    handles = {}
    for topico in (-1, *[topico for topico in GRUPOS if topico != -1]):
        x, y = zip(*pontos[topico], strict=True)
        _, _, cor, marcador = GRUPOS[topico]
        handles[topico] = ax.scatter(x, y, color=cor, marker=marcador, alpha=.60 if topico == -1 else .82, s=41)
    leg = ax.legend([handles[topico] for topico in GRUPOS],
                    [f"{nome} · {len(pontos[topico])}" for topico, (nome, _, _, _) in GRUPOS.items()],
                    loc="upper left", bbox_to_anchor=(1.038, 1.01), labelspacing=1.30,
                    frameon=False, fontsize=12, title="GRUPO  /  PONTOS NA AMOSTRA", title_fontsize=9)
    plt.setp(leg.get_texts(), color=TEXTO)
    leg.get_title().set_color(SECUNDARIO)
    fig.text(.084, .058, "A amostra inclui todos os grupos. A quantidade de pontos no mapa segue a amostragem por grupo.", color=SECUNDARIO, fontsize=10)
    fig.text(.084, .034, "A projeção em duas dimensões aproxima semelhanças entre os vetores dos textos.", color=SECUNDARIO, fontsize=10)
    fig.savefig(SAIDA / "mapa_neural_todos_os_grupos.png", dpi=160)
    plt.close(fig)


def main():
    atribuicoes = {r["musica_id"]: r for r in linhas(RESULTADOS / "atribuicoes.csv")}
    contagens, denominadores = preparar_series(atribuicoes)
    resumo, recorte, historico = auditar_cobertura(atribuicoes)
    exportar_tabela(contagens, denominadores)
    exportar_comparacao_por_artista()
    chaves = sorted(chave for chave in contagens if chave[0] == CONSOLIDADA and int(chave[1][:4]) >= INICIO_RECORTE)
    if sum(denominadores[chave] for chave in chaves) != resumo[recorte]["registros"]:
        raise ValueError("Os totais da cobertura e das séries divergem no recorte principal.")
    grafico_cobertura(resumo, recorte, historico, [faixa for _, faixa in chaves])
    fig = grafico_series(chaves, contagens, denominadores)
    fig.savefig(SAIDA / "panorama_dos_topicos.png", dpi=160)
    plt.close(fig)
    salvar_serie_animada(chaves, contagens, denominadores)
    mapa_neural()


if __name__ == "__main__":
    main()
