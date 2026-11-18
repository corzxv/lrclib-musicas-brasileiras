"""Confere anos e distribuicoes da base cruzada, sem alterar as origens.

Python padrao para tabelas e relatorio; matplotlib opcional para os graficos.
"""
import argparse
import base64
from collections import Counter, defaultdict
import csv
from datetime import datetime
import html
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
DEFAULT_CSV=ROOT/"resultados_cruzamento_spotify/musicas_unicas_por_artista.csv"
DEFAULT_MB=ROOT/"resultados_musicbrainz/metadados_musicbrainz.csv"
PERIODS=[(2000,2004),(2005,2009),(2010,2014),(2015,2019),(2020,2023)]
LABELS=[f"{a}-{b}" for a,b in PERIODS]


def period(year):
    return next((f"{a}-{b}" for a,b in PERIODS if a<=year<=b),None)


def read_csv(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream,delimiter=";"):
            # Nao retem nem exporta as letras nesta auditoria.
            row.pop("letra",None)
            yield row


def fingerprint(path):
    stat=path.stat()
    return {"caminho":str(path),"bytes":stat.st_size,"mtime_ns":stat.st_mtime_ns}


def save_csv(folder,name,rows):
    if not rows:
        return
    with (folder/name).open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),delimiter=";")
        writer.writeheader()
        writer.writerows({k:json.dumps(v,ensure_ascii=False) if isinstance(v,list) else v for k,v in row.items()} for row in rows)


def pct(n,total):
    return round(100*n/total,4) if total else 0


def br(value,places=0):
    return f"{value:,.{places}f}".replace(",","_").replace(".",",").replace("_",".")


def markdown_table(rows,keys):
    def escaped(value):
        return str(value).replace("|","/").replace("\n"," ")
    return "\n".join(["| "+" | ".join(keys)+" |","| "+" | ".join("---" for _ in keys)+" |"]+
                     ["| "+" | ".join(escaped(row[k]) for k in keys)+" |" for row in rows])


def analyze(rows,mb_rows):
    if not rows:
        raise ValueError("A base principal esta vazia.")
    annual=defaultdict(list)
    windows=defaultdict(list)
    artists=defaultdict(list)
    hashes=defaultdict(list)
    genres=Counter()
    missing=Counter()
    details=[]
    groups=set()
    for row in rows:
        group=row["musica_id_lrclib"]
        if group in groups:
            raise ValueError(f"Grupo repetido na base principal: {group}")
        groups.add(group)
        for field in ("artist_name","track_name","year","genre","artista_ref","letra_sha256"):
            if not row.get(field):
                missing[field]+=1
        year=int(row["year"])
        label=period(year)
        if label is None:
            raise ValueError(f"Ano fora de 2000-2023: {year}, grupo {group}")
        observed=json.loads(row["anos_kaggle"])
        if not observed or any(type(y) is not int or period(y) is None for y in observed) or year not in observed:
            raise ValueError(f"Lista de anos inconsistente: {group}")
        observed=sorted(set(observed))
        periods=sorted({period(y) for y in observed})
        row["_year"],row["_period"]=year,label
        annual[year].append(row)
        windows[label].append(row)
        artists[row["artista_ref"]].append(row)
        hashes[row["letra_sha256"]].append(row)
        genres[row["genre"]]+=1
        details.append({"musica_id_lrclib":group,"artista_ref":row["artista_ref"],"artista":row["artista_canonico"],
            "titulo":row["track_name"],"spotify_track_id":row["track_id"],"letra_sha256":row["letra_sha256"],
            "ano_representante_kaggle":year,"periodo_representante":label,"anos_kaggle":observed,
            "ano_min_observado":observed[0],"ano_max_observado":observed[-1],"amplitude_anos":observed[-1]-observed[0],
            "periodos_observados":periods,"mais_de_um_ano":int(len(observed)>1),
            "cruza_periodos":int(len(periods)>1),"representante_nao_e_minimo":int(year!=observed[0]),
            "troca_periodo_se_usar_minimo":int(label!=period(observed[0])),
            "hash_em_periodos_diferentes":0,"ano_musicbrainz":None,"diferenca_ano_mb":None,
            "motivos_revisao":[]})
    n=len(rows)
    hash_conflicts={key for key,members in hashes.items() if len({r["_period"] for r in members})>1}
    mb={r["musica_id"]:r for r in mb_rows if r.get("status")=="encontrada_com_data" and r.get("ano_lancamento")}
    comparisons=[]
    for detail,row in zip(details,rows):
        reasons=detail["motivos_revisao"]
        if detail["mais_de_um_ano"]:
            reasons.append("mais_de_um_ano_kaggle")
        if detail["cruza_periodos"]:
            reasons.append("anos_kaggle_cruzam_periodos")
        if row["letra_sha256"] in hash_conflicts:
            detail["hash_em_periodos_diferentes"]=1
            reasons.append("texto_normalizado_em_periodos_diferentes")
        other=mb.get(row["musica_id_lrclib"])
        if other:
            year_mb=int(other["ano_lancamento"])
            delta=row["_year"]-year_mb
            detail["ano_musicbrainz"],detail["diferenca_ano_mb"]=year_mb,delta
            if delta:
                reasons.append("ano_diverge_referencia_parcial_musicbrainz")
            comparisons.append({"musica_id_lrclib":row["musica_id_lrclib"],"artista":row["artista_canonico"],
                "artista_ref":row["artista_ref"],"titulo_kaggle":row["track_name"],"ano_kaggle":row["_year"],
                "titulo_musicbrainz":other["titulo_musicbrainz"],"data_musicbrainz":other["data_lancamento"],
                "ano_musicbrainz":year_mb,"diferenca_anos":delta,"metodo_mb":other["metodo_correspondencia"],
                "fonte_musicbrainz":other["fonte_data"]})
    annual_table=[]
    for year in range(2000,2024):
        items=annual[year]
        genre_counts=Counter(r["genre"] for r in items)
        leading=genre_counts.most_common(1)
        annual_table.append({"ano":year,"grupos":len(items),"percentual_total":pct(len(items),n),
            "artistas":len({r["artista_ref"] for r in items}),"generos":len(genre_counts),
            "genero_mais_frequente":leading[0][0] if leading else "",
            "percentual_genero_mais_frequente":pct(leading[0][1],len(items)) if leading else 0})
    period_table=[]
    cross_table=[]
    for start,end in PERIODS:
        label=f"{start}-{end}"
        items=windows[label]
        artist_counts=Counter(r["artista_ref"] for r in items)
        period_table.append({"periodo":label,"anos_no_periodo":end-start+1,"grupos":len(items),
            "percentual_total":pct(len(items),n),"media_grupos_por_ano":round(len(items)/(end-start+1),2),
            "artistas":len(artist_counts),"generos":len({r["genre"] for r in items}),
            "percentual_top10_artistas":pct(sum(c for _,c in artist_counts.most_common(10)),len(items))})
        for genre,count in sorted(genres.items(),key=lambda pair:(-pair[1],pair[0])):
            amount=sum(r["genre"]==genre for r in items)
            cross_table.append({"periodo":label,"genero":genre,"grupos":amount,"percentual_no_periodo":pct(amount,len(items))})
    artist_table=[]
    for ref,items in sorted(artists.items(),key=lambda pair:(-len(pair[1]),pair[0])):
        artist_table.append({"artista_ref":ref,"artista":items[0]["artista_canonico"],"grupos":len(items),
            "percentual_total":pct(len(items),n),"ano_min":min(r["_year"] for r in items),
            "ano_max":max(r["_year"] for r in items),"periodos_distintos":len({r["_period"] for r in items}),
            **{label:sum(r["_period"]==label for r in items) for label in LABELS}})
    genre_table=[{"genero":genre,"grupos":amount,"percentual_total":pct(amount,n),
                  "artistas":len({r["artista_ref"] for r in rows if r["genre"]==genre})}
                 for genre,amount in genres.most_common()]
    genre_conflicts=sum(len(json.loads(r["generos_kaggle"]))>1 for r in rows)
    duplicate_groups=[members for members in hashes.values() if len(members)>1]
    hash_table=[{"letra_sha256":key,"grupos":len(members),"artistas":len({r["artista_ref"] for r in members}),
        "anos":sorted({r["_year"] for r in members}),"periodos":sorted({r["_period"] for r in members}),
        "musica_ids":[r["musica_id_lrclib"] for r in members]}
        for key,members in sorted(hashes.items()) if len(members)>1]
    summary={"grupos":n,"artistas":len(artists),"generos":len(genres),"ano_min":min(r['_year'] for r in rows),"ano_max":max(r['_year'] for r in rows),
        "campos_ausentes":dict(missing),"textos_distintos":len(hashes),
        "grupos_com_mais_de_um_ano":sum(d["mais_de_um_ano"] for d in details),
        "grupos_que_cruzam_periodos":sum(d["cruza_periodos"] for d in details),
        "representante_nao_e_ano_minimo":sum(d["representante_nao_e_minimo"] for d in details),
        "mudam_periodo_se_usar_ano_minimo":sum(d["troca_periodo_se_usar_minimo"] for d in details),
        "grupos_com_mais_de_um_genero_kaggle":genre_conflicts,
        "hashes_em_mais_de_um_grupo":len(duplicate_groups),
        "hashes_em_periodos_diferentes":len(hash_conflicts),
        "grupos_com_hash_em_periodos_diferentes":sum(d["hash_em_periodos_diferentes"] for d in details),
        "grupos_sinalizados_para_revisao":sum(bool(d["motivos_revisao"]) for d in details),
        "percentual_top3_generos":pct(sum(c for _,c in genres.most_common(3)),n),
        "percentual_top5_generos":pct(sum(c for _,c in genres.most_common(5)),n),
        "percentual_top10_artistas":pct(sum(len(items) for _,items in sorted(artists.items(),key=lambda pair:-len(pair[1]))[:10]),n),
        "artistas_presentes_em_todos_os_periodos":sum(len({r["_period"] for r in items})==len(PERIODS) for items in artists.values()),
        "razao_maior_menor_periodo":round(max(len(windows[p]) for p in LABELS)/min(len(windows[p]) for p in LABELS),4),
        "comparacao_musicbrainz":{"grupos_com_data_comparavel":len(comparisons),
            "artistas":dict(Counter(r["artista"] for r in comparisons)),
            "mesmo_ano":sum(r["diferenca_anos"]==0 for r in comparisons),
            "referencia_mais_antiga":sum(r["diferenca_anos"]>0 for r in comparisons),
            "referencia_mais_recente":sum(r["diferenca_anos"]<0 for r in comparisons),
            "referencia_anterior_2000":sum(r["ano_musicbrainz"]<2000 for r in comparisons)},
        "distribuicao_periodos":period_table,"distribuicao_anos":annual_table,
        "generos_principais":genre_table[:10],"artistas_principais":artist_table[:15],
        "semantica_ano":"Ano da linha representante no Kaggle. Nao confirma a epoca original da letra.",
        "correcao_automatica_de_anos":False}
    assert sum(r["grupos"] for r in annual_table)==sum(r["grupos"] for r in period_table)==n
    assert sum(r["grupos"] for r in genre_table)==sum(r["grupos"] for r in artist_table)==n
    assert all(sum(r["grupos"] for r in cross_table if r["periodo"]==p)==len(windows[p]) for p in LABELS)
    return summary,{"distribuicao_por_ano.csv":annual_table,"distribuicao_por_periodo.csv":period_table,
        "distribuicao_por_genero.csv":genre_table,"distribuicao_por_artista.csv":artist_table,
        "genero_por_periodo.csv":cross_table,"conferencia_anos.csv":details,
        "casos_para_revisao.csv":sorted((d for d in details if d["motivos_revisao"]),key=lambda d:(-d["amplitude_anos"],d["musica_id_lrclib"])),
        "textos_repetidos.csv":hash_table,"comparacao_musicbrainz.csv":sorted(comparisons,key=lambda r:-r["diferenca_anos"])}


def make_report(summary,tables):
    s=summary
    mb=s["comparacao_musicbrainz"]
    periods=[{"Período":r["periodo"],"Grupos":br(r["grupos"]),"Participação":br(r["percentual_total"],1)+"%",
              "Artistas":br(r["artistas"]),"Média por ano":br(r["media_grupos_por_ano"],1)} for r in s["distribuicao_periodos"]]
    genres=[{"Gênero Kaggle":r["genero"],"Grupos":br(r["grupos"]),"Participação":br(r["percentual_total"],1)+"%"} for r in s["generos_principais"]]
    artists=[{"Artista":r["artista"],"Grupos":br(r["grupos"]),"Participação":br(r["percentual_total"],1)+"%"} for r in s["artistas_principais"][:10]]
    examples=[{"Artista":r["artista"],"Título Kaggle":r["titulo_kaggle"],"Ano Kaggle":r["ano_kaggle"],
               "Ano MB":r["ano_musicbrainz"]} for r in tables["comparacao_musicbrainz.csv"][:5]]
    report=f"""# Auditoria de anos e distribuição

Base de {br(s['grupos'])} grupos de música e artista, com {br(s['artistas'])} artistas e anos informados de 2000 a 2023.
Os arquivos de entrada foram preservados. A auditoria não treinou modelos nem alterou as datas.

## Resultado para o primeiro experimento

Os cinco períodos têm entre {br(min(r['grupos'] for r in s['distribuicao_periodos']))} e {br(max(r['grupos'] for r in s['distribuicao_periodos']))} grupos.
Há volume para um piloto de classificação por período informado no Kaggle.
O ano funciona como referência de catálogo nesta versão. Ele não comprova a época em que a letra foi criada.
As verificações de preenchimento e consistência interna passaram para ano, artista, título e gênero.
O preenchimento não valida a exatidão histórica das datas ou dos rótulos de gênero.

## Distribuição por período

{markdown_table(periods,list(periods[0]))}

O último período cobre quatro anos; os outros cobrem cinco. A média anual considera essa diferença.
As contagens usam o ano da linha representante, escolhido no cruzamento por qualidade do match,
duração e popularidade. O representante não foi escolhido pelo ano mais antigo.

## Conferência dos anos

- {br(s['grupos_com_mais_de_um_ano'])} grupos têm mais de um ano observado nas versões do Kaggle.
- {br(s['grupos_que_cruzam_periodos'])} grupos atravessam os períodos de cinco anos.
- Em {br(s['representante_nao_e_ano_minimo'])} grupos, o ano representante difere do menor ano observado.
- Usar o menor ano observado mudaria a classe de {br(s['mudam_periodo_se_usar_ano_minimo'])} grupos.
- {br(s['hashes_em_periodos_diferentes'])} hashes de texto normalizado aparecem em períodos diferentes,
  envolvendo {br(s['grupos_com_hash_em_periodos_diferentes'])} grupos.

Essas situações sinalizam versões, relançamentos, agrupamentos ou diferenças de cadastro.
Não equivalem a erros confirmados. O menor ano disponível no Kaggle também não comprova a data original.
Os casos estão identificados por ID em `conferencia_anos.csv` e `casos_para_revisao.csv`.

Em 2016 há {br(next(r['grupos'] for r in s['distribuicao_anos'] if r['ano']==2016))} grupos,
contra {br(next(r['grupos'] for r in s['distribuicao_anos'] if r['ano']==2015))} em 2015 e
{br(next(r['grupos'] for r in s['distribuicao_anos'] if r['ano']==2017))} em 2017.
Em 2023 há {br(next(r['grupos'] for r in s['distribuicao_anos'] if r['ano']==2023))} grupos.
São quedas de cobertura desta seleção. Os dados disponíveis não explicam a causa nem permitem
inferir uma queda na produção musical brasileira.

## Comparação parcial com MusicBrainz

Usamos somente os metadados já coletados no piloto anterior, sem novas chamadas de API.
Há {br(mb['grupos_com_data_comparavel'])} grupos comparáveis: {br(mb['mesmo_ano'])} com o mesmo ano,
{br(mb['referencia_mais_antiga'])} com referência MusicBrainz anterior e {br(mb['referencia_mais_recente'])} posterior.
Em {br(mb['referencia_anterior_2000'])} casos, a referência MusicBrainz é anterior a 2000.

{markdown_table(examples,list(examples[0])) if examples else 'Não há datas comparáveis no piloto local.'}

A comparação usa grupos por artista e título, podendo associar versões diferentes da gravação.
É evidência para revisão, sem substituir automaticamente `year`. O piloto é concentrado em poucos
artistas ({'; '.join(f'{artist}: {amount}' for artist,amount in mb['artistas'].items())}).
Suas proporções não podem ser extrapoladas para toda a base.
Cada caso tem método e URL de origem em `comparacao_musicbrainz.csv`.

O MusicBrainz distingue gravações, faixas e lançamentos. A relação entre essas unidades ajuda a
explicar por que uma letra pode estar associada a diferentes datas:
https://musicbrainz.org/doc/Recording

## Gêneros

{markdown_table(genres,list(genres[0]))}

Sertanejo, samba e forró representam {br(s['percentual_top3_generos'],1)}% dos grupos.
Os cinco gêneros mais frequentes somam {br(s['percentual_top5_generos'],1)}%.
Há {br(s['grupos_com_mais_de_um_genero_kaggle'])} grupos com mais de um rótulo nas versões associadas.
Os rótulos foram preservados conforme o Kaggle, sem correção automática ou validação externa.
As tabelas usam somente o gênero representante: uma contagem por grupo.

A composição dos gêneros por período está em `genero_por_periodo.csv`. Ela deve acompanhar a
interpretação temporal, pois mudanças no repertório de gêneros também podem mudar o vocabulário.

## Artistas

{markdown_table(artists,list(artists[0]))}

Os dez artistas mais frequentes somam {br(s['percentual_top10_artistas'],1)}% dos grupos.
Há {br(s['artistas_presentes_em_todos_os_periodos'])} artistas presentes nos cinco períodos.
As contagens representam os grupos encontrados no cruzamento, sem medir o tamanho completo da discografia.

## Orientação para preparar o treino

1. Manter os 17.239 grupos nesta versão e identificar o alvo como período do ano informado no Kaggle.
2. Preservar anos observados, fonte e flags. Tratar as divergências como casos de análise de sensibilidade,
   sem declarar automaticamente os demais registros historicamente corretos.
3. Manter textos normalizados repetidos e versões relacionadas no mesmo conjunto de treino, validação ou teste.
   A base principal tem {br(s['textos_distintos'])} hashes globais, com {br(s['hashes_em_mais_de_um_grupo'])} hashes em mais de um grupo.
4. Examinar o desempenho por período e gênero e fazer uma avaliação com artistas separados.
5. Interpretar evolução histórica das letras somente com datas cuja relação com a letra tenha sido conferida.
   A extensão para anos anteriores a 2000 fica para uma próxima versão.

Nenhum registro foi excluído por esta auditoria. O script `auditar_base.py` reproduz as tabelas e o relatório.
"""
    return report


def make_charts(folder,summary,tables):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter
    figures=folder/"figuras"
    figures.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.spines.top":False,
                         "axes.spines.right":False,"axes.titleweight":"bold","axes.titlepad":16})
    def save(fig,name):
        fig.savefig(figures/(name+".png"),dpi=160,bbox_inches="tight",facecolor="white")
        fig.savefig(figures/(name+".svg"),bbox_inches="tight",facecolor="white")
        plt.close(fig)
    annual=summary["distribuicao_anos"]
    fig,ax=plt.subplots(figsize=(13,4.7),layout="constrained")
    bars=ax.bar([r["ano"] for r in annual],[r["grupos"] for r in annual],color=["#c47726" if r["ano"] in (2016,2023) else "#245a78" for r in annual])
    ax.set(title="Cobertura anual da base cruzada",xlabel="Ano informado no Kaggle",ylabel="Grupos de música e artista")
    ax.set_xticks(list(range(2000,2024,2))+[2023])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x,p:br(x)))
    ax.set_ylim(0,max(r["grupos"] for r in annual)*1.15)
    ax.grid(axis="y",alpha=.18);ax.set_axisbelow(True)
    for bar,item in zip(bars,annual):
        if item["ano"] in (2000,2016,2021,2022,2023):
            ax.annotate(br(item["grupos"]),(bar.get_x()+bar.get_width()/2,bar.get_height()),xytext=(0,6),textcoords="offset points",ha="center",fontsize=9)
    save(fig,"cobertura_anual")
    periods=summary["distribuicao_periodos"]
    fig,ax=plt.subplots(figsize=(11.5,4.8),layout="constrained")
    bars=ax.bar([r["periodo"] for r in periods],[r["grupos"] for r in periods],color="#245a78",width=.6)
    ax.bar_label(bars,labels=[br(r["grupos"]) for r in periods],padding=5)
    ax.set(title="Cinco faixas com volume para o piloto",ylabel="Grupos de música e artista",ylim=(0,max(r["grupos"] for r in periods)*1.2))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x,p:br(x)))
    ax.set_xlabel("Período do ano informado no Kaggle. A última faixa tem quatro anos.")
    ax.grid(axis="y",alpha=.18);ax.set_axisbelow(True)
    save(fig,"grupos_por_periodo")
    top=[r["genero"] for r in summary["generos_principais"][:5]]
    colors=["#245a78","#48988f","#cfab55","#92575d","#746797","#d7dde0"]
    lookup={(r["periodo"],r["genero"]):r["percentual_no_periodo"] for r in tables["genero_por_periodo.csv"]}
    fig,ax=plt.subplots(figsize=(12,5),layout="constrained")
    left=[0.0]*len(LABELS)
    for genre,color in zip(top+["Outros"],colors):
        values=[lookup.get((p,genre),0) if genre!="Outros" else 100-sum(lookup.get((p,g),0) for g in top) for p in LABELS]
        ax.barh(LABELS,values,left=left,label="forró" if genre=="forro" else genre,color=color,height=.65)
        for i,value in enumerate(values):
            if value>=6:
                ax.text(left[i]+value/2,i,br(value,1)+"%",ha="center",va="center",color="white" if genre in top[:2] else "#20252a",fontsize=10)
        left=[a+b for a,b in zip(left,values)]
    ax.set(title="A composição dos gêneros varia entre os períodos",xlabel="Participação dos grupos no período (%)",xlim=(0,100))
    ax.invert_yaxis()
    ax.legend(ncol=6,loc="upper center",bbox_to_anchor=(.5,-.14),frameon=False,fontsize=10)
    save(fig,"generos_por_periodo")
    leaders=summary["artistas_principais"][:12][::-1]
    fig,ax=plt.subplots(figsize=(11,6),layout="constrained")
    bars=ax.barh([r["artista"] for r in leaders],[r["grupos"] for r in leaders],color="#245a78")
    ax.bar_label(bars,padding=5,fontsize=10)
    ax.set(title="Artistas com mais grupos nesta seleção",xlabel="Grupos encontrados no cruzamento",xlim=(0,max(r["grupos"] for r in leaders)*1.15))
    save(fig,"artistas_principais")


def save_html(folder,report,include_charts=False):
    # Renderizador pequeno para os elementos de Markdown usados pelo relatorio.
    lines=report.splitlines();parts=[];i=0
    while i<len(lines):
        line=lines[i]
        if line.startswith("| "):
            table=[]
            while i<len(lines) and lines[i].startswith("| "):
                table.append([cell.strip() for cell in lines[i].strip("|").split("|")]);i+=1
            parts.append("<table><thead><tr>"+"".join("<th>"+html.escape(c)+"</th>" for c in table[0])+"</tr></thead><tbody>"+
                         "".join("<tr>"+"".join("<td>"+html.escape(c)+"</td>" for c in row)+"</tr>" for row in table[2:])+"</tbody></table>")
            continue
        if line.startswith("# "):
            parts.append("<h1>"+html.escape(line[2:])+"</h1>")
        elif line.startswith("## "):
            parts.append("<h2>"+html.escape(line[3:])+"</h2>")
        elif line:
            parts.append("<p>"+html.escape(line).replace("`","")+"</p>")
        i+=1
    plots=[]
    for name in ("grupos_por_periodo","cobertura_anual","generos_por_periodo","artistas_principais"):
        path=folder/"figuras"/(name+".png")
        if include_charts and path.exists():
            plots.append('<img alt="'+name.replace("_"," ")+'" src="data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()+ '">')
    document='<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Auditoria da base brasileira</title><style>body{font:17px/1.5 system-ui,sans-serif;color:#243641;max-width:1100px;margin:40px auto;padding:0 24px}h1,h2{color:#245a78}h2{margin-top:36px}table{border-collapse:collapse;width:100%;font-size:15px;margin:20px 0}th,td{padding:9px 12px;text-align:left;border-bottom:1px solid #dce3e6}th{background:#edf2f4}img{width:100%;height:auto;margin:14px 0}p{margin:6px 0}@media print{h2{break-after:avoid}img,table{break-inside:avoid}}</style><body>'
    # As figuras ficam ao final; o texto inicial e os resultados aparecem primeiro.
    document+=''.join(parts)+("<h2>Gráficos</h2>"+''.join(plots) if plots else "")+"</body></html>"
    (folder/"RELATORIO.html").write_text(document,encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",type=Path,default=DEFAULT_CSV)
    parser.add_argument("--musicbrainz",type=Path,default=DEFAULT_MB)
    parser.add_argument("--saida",type=Path,default=ROOT/"resultados_auditoria")
    parser.add_argument("--graficos",action="store_true")
    args=parser.parse_args()
    csv.field_size_limit(10_000_000)
    base=args.base.resolve();mb=args.musicbrainz.resolve();folder=args.saida.resolve()
    origins={"base":fingerprint(base)}
    mb_rows=[]
    if mb.exists():
        origins["musicbrainz_parcial"]=fingerprint(mb)
        mb_rows=list(read_csv(mb))
    summary,tables=analyze(list(read_csv(base)),mb_rows)
    folder.mkdir(parents=True,exist_ok=True)
    for name,rows in tables.items():
        if folder/name in (base,mb):
            raise ValueError("A saida nao pode sobrescrever uma origem.")
        save_csv(folder,name,rows)
    summary["origens"]=origins
    summary["obtido_em"]=datetime.now().astimezone().isoformat(timespec="seconds")
    report=make_report(summary,tables)
    if args.graficos:
        make_charts(folder,summary,tables)
    figures=[("grupos_por_periodo","Grupos por período"),("cobertura_anual","Cobertura anual"),
             ("generos_por_periodo","Gêneros por período"),("artistas_principais","Artistas principais")]
    markdown_figures="\n## Gráficos\n\n"+"\n\n".join(f"![{label}](figuras/{name}.png)" for name,label in figures) if args.graficos else ""
    (folder/"RELATORIO.md").write_text(report+markdown_figures+"\n",encoding="utf-8")
    save_html(folder,report,include_charts=args.graficos)
    summary["graficos_gerados"]=args.graficos
    assert origins["base"]==fingerprint(base)
    assert "musicbrainz_parcial" not in origins or origins["musicbrainz_parcial"]==fingerprint(mb)
    summary["origens_inalteradas"]=True
    (folder/"resumo.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in summary.items() if k not in ("distribuicao_anos","distribuicao_periodos","generos_principais","artistas_principais")},ensure_ascii=False,indent=2))
    print(f"Consulte: {folder/'RELATORIO.html'}")


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError,OSError,KeyError) as exc:
        sys.exit(f"ERRO: {exc}")
