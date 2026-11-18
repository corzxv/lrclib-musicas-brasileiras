"""Cruza o CSV Kaggle com o recorte brasileiro LRCLIB, sem API ou fuzzy match.

Artista e titulo normalizados, duracao em segundos e casos ambiguos separados.
"""
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
import argparse
import csv
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import random
import re
import sqlite3
import sys
import time
import unicodedata

ROOT=Path(__file__).resolve().parent
DEFAULT_CSV=Path(r"C:\Users\Concursos Felipe\Documents\UnB\TCC\data\raw\spotify\spotify_data.csv")
DEFAULT_DB=ROOT/"resultados_brasileiros/base_brasileira.sqlite3"
NUMERIC={"indice_csv","popularity","year","duration_ms","danceability","energy","key","loudness",
         "mode","speechiness","acousticness","instrumentalness","liveness","valence","tempo","time_signature"}
EXTRA=["status_match","metodo_match","musica_id_lrclib","lrclib_track_id","lyrics_id",
       "artista_canonico","artista_ref","artista_lrclib","titulo_lrclib","duracao_lrclib_seg",
       "diferenca_duracao_seg","letra_sha256","qtd_candidatos","qtd_grupos_compativeis",
       "candidato_track_id","candidato_diferenca_seg"]


def basic(text):
    return " ".join(unicodedata.normalize("NFKC",text or "").casefold().split())


def folded(text,artist=False):
    text=unicodedata.normalize("NFKD",text or "").casefold()
    text="".join(char for char in text if not unicodedata.combining(char))
    if artist:
        text=text.replace("&"," e ")
    # Conserva as palavras de versao: ao vivo, remix, medley e participacoes.
    return " ".join(re.sub(r"[^\w\s]"," ",text).split())


@lru_cache(maxsize=100000)
def artist_keys(text):
    return basic(text),folded(text,artist=True)


def number(value):
    try:
        parsed=float(value)
        return parsed if math.isfinite(parsed) else None
    except (ValueError,TypeError):
        return None


@dataclass(frozen=True,slots=True)
class Candidate:
    track_id:int
    lyrics_id:int
    musica_id:str
    title:str
    artist:str
    canonical:str
    artist_ref:str
    duration:float|None
    text_hash:str
    score:float
    words:int


class Index:
    def __init__(self):
        self.strict=defaultdict(lambda:defaultdict(list))
        self.loose=defaultdict(lambda:defaultdict(list))
        self.count=0

    def add(self,item):
        names={item.artist,item.canonical}
        for key in {artist_keys(name)[0] for name in names}:
            if key and basic(item.title):
                self.strict[key][basic(item.title)].append(item)
        for key in {artist_keys(name)[1] for name in names}:
            if key and folded(item.title):
                self.loose[key][folded(item.title)].append(item)
        self.count+=1

    def match(self,row,tolerance):
        a1,a2=artist_keys(row.get("artist_name",""))
        candidates=self.strict.get(a1,{}).get(basic(row.get("track_name","")),[])
        method="caixa_espacos"
        if not candidates:
            candidates=self.loose.get(a2,{}).get(folded(row.get("track_name","")),[])
            method="acentos_pontuacao"
        result={field:None for field in EXTRA}
        result.update(metodo_match=method,qtd_candidatos=len(candidates),qtd_grupos_compativeis=0)
        if not candidates:
            result["metodo_match"]=None
            result["status_match"]="sem_titulo_no_recorte" if a1 in self.strict or a2 in self.loose else "sem_artista_no_recorte"
            return result,None
        milliseconds=number(row.get("duration_ms"))
        duration=milliseconds/1000 if milliseconds is not None and milliseconds>0 else None
        distances=[(abs(item.duration-duration),item) for item in candidates
                   if duration is not None and item.duration is not None and item.duration>0]
        distances.sort(key=lambda pair:(pair[0],-pair[1].score,-pair[1].words,pair[1].track_id))
        if distances:
            result.update(candidato_track_id=distances[0][1].track_id,candidato_diferenca_seg=round(distances[0][0],6))
        compatible=[pair for pair in distances if pair[0]<=tolerance]
        groups={pair[1].musica_id for pair in compatible}
        result["qtd_grupos_compativeis"]=len(groups)
        if not compatible:
            result["status_match"]="revisar_duracao"
            return result,None
        if len(groups)>1:
            result["status_match"]="revisar_multiplos_grupos"
            return result,None
        delta,best=compatible[0]
        result.update(status_match="encontrada",musica_id_lrclib=best.musica_id,lrclib_track_id=best.track_id,
            lyrics_id=best.lyrics_id,artista_canonico=best.canonical,artista_ref=best.artist_ref,
            artista_lrclib=best.artist,titulo_lrclib=best.title,duracao_lrclib_seg=best.duration,
            diferenca_duracao_seg=round(delta,6),letra_sha256=best.text_hash)
        return result,best


def source_connection(path):
    if not path.is_file():
        raise ValueError(f"Base nao encontrada: {path}")
    wal=Path(str(path)+"-wal")
    if wal.exists() and wal.stat().st_size:
        raise ValueError("A origem tem WAL ativo. Termine a extracao antes de cruzar.")
    conn=sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def load_index(source):
    state=source.execute("SELECT valor FROM estado WHERE chave='execucao'").fetchone()
    if not state or json.loads(state[0]).get("status")!="concluido":
        raise ValueError("A extracao brasileira precisa estar concluida.")
    index=Index()
    # Inclui as versoes dos grupos aprovados, para comparar duracoes equivalentes.
    rows=source.execute("""SELECT p.track_id,p.lyrics_id,p.grupo_id,p.titulo,p.artista,a.nome,
        p.artista_ref,p.duracao,p.texto_sha256,p.score_letra,p.palavras
        FROM musicas m JOIN portugues p ON p.grupo_id=m.grupo_id
        JOIN artistas_referencia a ON a.id=p.artista_ref
        WHERE m.conflito_letra=0 AND p.origem_status='br_referencia'""")
    for row in rows:
        index.add(Candidate(row[0],row[1],row[2],row[3] or "",row[4] or "",row[5] or "",row[6],
                            number(row[7]),row[8],row[9] or 0,row[10] or 0))
    return index


def fingerprint(path):
    info=path.stat()
    return {"caminho":str(path),"bytes":info.st_size,"mtime_ns":info.st_mtime_ns}


def sample_rows(reader,size,seed):
    rng=random.Random(seed)
    sample=[]
    total=0
    for total,row in enumerate(reader,1):
        if total<=size:
            sample.append((total,row))
        else:
            position=rng.randrange(total)
            if position<size:
                sample[position]=(total,row)
    return [row for _,row in sorted(sample)],total


def remember(bucket,key,row,match,candidate):
    ident=row["track_id"]
    priority=(match["metodo_match"]=="caixa_espacos",-match["diferenca_duracao_seg"],number(row.get("popularity")) or 0,ident)
    item=bucket.get(key)
    if item is None:
        item=bucket[key]={"priority":priority,"row":row,"match":match,"candidate":candidate,
            "ids":set(),"genres":set(),"years":set(),"groups":set()}
    if priority>item["priority"]:
        item.update(priority=priority,row=row,match=match,candidate=candidate)
    item["ids"].add(ident)
    if row.get("genre"):
        item["genres"].add(row["genre"])
    year=number(row.get("year"))
    if year is not None and year.is_integer():
        item["years"].add(int(year))
    item["groups"].add(candidate.musica_id)


def export_selected(source,folder,name,items,fields,unique_fields):
    with (folder/(name+".csv.tmp")).open("w",encoding="utf-8-sig",newline="") as stream, \
            gzip.open(folder/(name+".jsonl.gz.tmp"),"wt",encoding="utf-8") as json_stream:
        writer=csv.DictWriter(stream,fieldnames=fields+EXTRA+unique_fields,delimiter=";")
        writer.writeheader()
        for key,item in sorted(items.items()):
            candidate=item["candidate"]
            lyric=source.execute("SELECT letra,texto_sha256 FROM portugues WHERE track_id=?",(candidate.track_id,)).fetchone()
            if lyric is None or lyric[1]!=candidate.text_hash:
                raise ValueError("A letra selecionada nao corresponde ao indice.")
            extra={"qtd_spotify_ids":len(item["ids"]),"spotify_ids_reunidos":sorted(item["ids"]),
                "generos_kaggle":sorted(item["genres"]),"anos_kaggle":sorted(item["years"]),
                "grupos_lrclib_reunidos":sorted(item["groups"]),"letra":lyric[0]}
            value={**item["row"],**item["match"],**extra}
            writer.writerow({name:json.dumps(v,ensure_ascii=False) if isinstance(v,list) else v for name,v in value.items()})
            typed={name:(number(v) if name in NUMERIC else v) for name,v in value.items()}
            json_stream.write(json.dumps(typed,ensure_ascii=False)+"\n")


def run(csv_path,db_path,folder,tolerance=5,sample=0,seed=20261117):
    tick=time.monotonic()
    outputs=("correspondencias.csv","musicas_unicas_por_artista.csv","musicas_unicas_por_artista.jsonl.gz",
             "letras_unicas_por_artista.csv","letras_unicas_por_artista.jsonl.gz","resumo.json")
    protected={csv_path.resolve(),db_path.resolve()}
    if any((folder/name).resolve() in protected or (folder/(name+".tmp")).resolve() in protected for name in outputs):
        raise ValueError("A pasta de saida nao pode sobrescrever uma origem.")
    before={"csv":fingerprint(csv_path),"base_lrclib":fingerprint(db_path)}
    folder.mkdir(parents=True,exist_ok=True)
    counts=Counter()
    methods=Counter()
    best_by_text={}
    best_by_group={}
    artists=set()
    spotify_ids=set()
    unique_fields=["qtd_spotify_ids","spotify_ids_reunidos","generos_kaggle","anos_kaggle","grupos_lrclib_reunidos","letra"]
    with closing(source_connection(db_path)) as source:
        print("Carregando metadados e versoes da selecao brasileira...",flush=True)
        index=load_index(source)
        print(f"Indice pronto: {index.count:,} versoes. Lendo o CSV...",flush=True)
        with csv_path.open(encoding="utf-8-sig",newline="") as incoming:
            reader=csv.DictReader(incoming)
            required={"artist_name","track_name","track_id","duration_ms"}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError("CSV precisa de artist_name, track_name, track_id e duration_ms.")
            fields=[name or "indice_csv" for name in reader.fieldnames]
            if len(set(fields))!=len(fields) or set(fields)&set(EXTRA+unique_fields):
                raise ValueError("Ha colunas duplicadas ou reservadas no CSV.")
            rows,total_input=sample_rows(reader,sample,seed) if sample else (reader,None)
            complete_temp=folder/"correspondencias.csv.tmp"
            with complete_temp.open("w",encoding="utf-8-sig",newline="") as stream:
                writer=csv.DictWriter(stream,fieldnames=fields+EXTRA,delimiter=";")
                writer.writeheader()
                for processed,original in enumerate(rows,1):
                    row={name or "indice_csv":value for name,value in original.items()}
                    ident=row["track_id"]
                    if not ident or ident in spotify_ids:
                        raise ValueError("IDs Spotify ausentes ou repetidos no trecho processado.")
                    spotify_ids.add(ident)
                    match,candidate=index.match(row,tolerance)
                    counts[match["status_match"]]+=1
                    writer.writerow({**row,**match})
                    if candidate:
                        methods[match["metodo_match"]]+=1
                        artists.add(candidate.artist_ref)
                        key=(candidate.artist_ref,candidate.text_hash or candidate.musica_id)
                        remember(best_by_text,key,row,match,candidate)
                        remember(best_by_group,candidate.musica_id,row,match,candidate)
                    if processed%100000==0:
                        print(f"Processadas: {processed:,} | encontradas: {counts['encontrada']:,} | letras/artista: {len(best_by_text):,}",flush=True)
        processed=sum(counts.values())
        print("Salvando musicas por grupo e a tabela auxiliar de textos...",flush=True)
        export_selected(source,folder,"musicas_unicas_por_artista",best_by_group,fields,unique_fields)
        export_selected(source,folder,"letras_unicas_por_artista",best_by_text,fields,unique_fields)
        if before!={"csv":fingerprint(csv_path),"base_lrclib":fingerprint(db_path)}:
            raise ValueError("Uma origem mudou durante a leitura; resultados nao publicados.")
        result={"status":"concluido","obtido_em":datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "modo":"amostra_aleatoria" if sample else "csv_completo","semente":seed if sample else None,
            "origens":before,"escopo":"Selecao brasileira LRCLIB; nao consulta o dump completo nesta etapa.",
            "linhas_no_csv":total_input if sample else processed,"linhas_processadas":processed,
            "contagens":dict(counts),"metodos_dos_matches":dict(methods),
            "musicas_unicas_por_artista":len(best_by_group),
            "letras_unicas_por_artista":len(best_by_text),"textos_distintos_globais":len({key[1] for key in best_by_text}),
            "artistas_identificados":len(artists),"versoes_lrclib_indexadas":index.count,
            "tolerancia_duracao_seg":tolerance,"segundos":round(time.monotonic()-tick,2),
            "criterio_unicidade":"Principal: grupo de artista + titulo-base da extracao. Auxiliar: artista + hash do texto. Nao comprova composicoes unicas.",
            "criterio_representante":"Match mais estrito, menor diferenca de duracao e maior popularidade; ano e genero originais preservados.",
            "aviso_ano":"year e mantido conforme o Kaggle; nao e interpretado como ano de composicao."}
        report_temp=folder/"resumo.json.tmp"
        report_temp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        for name in outputs:
            (folder/(name+".tmp")).replace(folder/name)
        print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
        print(f"Consulte: {folder}",flush=True)
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv",type=Path,default=DEFAULT_CSV)
    parser.add_argument("--banco",type=Path,default=DEFAULT_DB)
    parser.add_argument("--saida",type=Path)
    parser.add_argument("--tolerancia-segundos",type=float,default=5)
    parser.add_argument("--amostra",type=int,default=0,help="Amostra aleatoria de N linhas; 0=CSV inteiro.")
    parser.add_argument("--semente",type=int,default=20261117)
    args=parser.parse_args()
    if args.amostra<0 or not math.isfinite(args.tolerancia_segundos) or args.tolerancia_segundos<0:
        parser.error("Use amostra e tolerancia >=0.")
    folder=(args.saida or ROOT/("resultados_cruzamento_piloto" if args.amostra else "resultados_cruzamento_spotify")).resolve()
    run(args.csv.resolve(),args.banco.resolve(),folder,args.tolerancia_segundos,args.amostra,args.semente)


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError,ValueError,sqlite3.Error) as exc:
        print(f"ERRO: {exc}",file=sys.stderr)
        sys.exit(1)
