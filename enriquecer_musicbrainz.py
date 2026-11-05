"""Acrescenta datas e generos do MusicBrainz, preservando toda a base LRCLIB.

Sem chave de API. Consulta catalogos por artista, com cache e retomada.
"""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime, timezone
from difflib import SequenceMatcher, get_close_matches
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
API = "https://musicbrainz.org/ws/2/"
USER_AGENT = "LRCLIBBrazilStudy/0.2 (https://github.com/corzxv/lrclib-musicas-brasileiras)"
VERSION = 1
GENERIC = {"intro", "outro", "introducao", "abertura", "vinheta", "instrumental", "final"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalized(text):
    text = unicodedata.normalize("NFKD",text or "").casefold()
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^\w\s]"," ",text).split())


def title_key(title, artist=""):
    text = title or ""
    text = re.sub(r"^\s*\d{1,3}\s*(?:[.):]\s*|[-–—]\s+)", "",text)
    if artist:
        text=re.sub(r"^\s*\d{1,3}\s+(?="+re.escape(artist)+r"\b)","",text,flags=re.I)
    # Remove o nome do proprio artista quando ele foi incorporado ao titulo.
    pieces = re.split(r"\s+[-–—/]\s+",text,maxsplit=1)
    if len(pieces)==2 and normalized(pieces[0])==normalized(artist):
        text=pieces[1]
    qualifier = r"(?:ao vivo|\blive\b|ac[uú]stic[oa]|unplugged|remaster|\bfeat\b|\bft\b|\bpart\.|participa[cç][aã]o|multishow|clipe oficial|official (?:video|audio)|album version|radio edit)"
    def bracket(match):
        content=match[1].strip()
        is_year=bool(re.fullmatch(r"(?:18|19|20)\d{2}",content))
        guest=bool(re.match(r"com\s+\S+\s+\S+",content,re.I))
        return " " if is_year or guest or re.search(qualifier,content,re.I) else match[0]
    text = re.sub(r"[\[(]([^\]\)]+)[\])]",bracket,text)
    text = re.sub(r"\s+[-–—]\s+(?:(?:\d{4}\s+)?(?:digital\s+)?)"+qualifier+r".*$","",text,flags=re.I)
    text = re.sub(r"\s+(?:feat\.?|ft\.?|part\.|featuring)\s+.*$","",text,flags=re.I)
    text = re.sub(r"\s+lan[cç]amento\s+\d{4}.*$","",text,flags=re.I)
    return normalized(text)


def valid_date(value):
    """Mantem ano/mes/dia conforme a fonte, sem inventar 01/01."""
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?",value):
        return None
    parts=[int(part) for part in value.split("-")]
    year=parts[0]
    if not 1800 <= year <= date.today().year+1:
        return None
    try:
        date(year,parts[1] if len(parts)>1 else 1,parts[2] if len(parts)>2 else 1)
    except ValueError:
        return None
    return {"valor":value,"ano":year,"precisao":("year","month","day")[len(parts)-1],
            "ordem":tuple(parts+[0]*(3-len(parts)))}


def genres(data):
    # Tags livres nao sao rotuladas automaticamente como generos.
    return sorted({item["name"] for item in data.get("genres",[])
                   if item.get("name") and item.get("count",1)>0})


class APIError(Exception):
    pass


class RequestBudget(Exception):
    pass


class MusicBrainz:
    def __init__(self,cache,interval=1.1,budget=0):
        self.cache=Path(cache)
        self.cache.mkdir(parents=True,exist_ok=True)
        self.interval=max(1.05,interval)
        self.budget=budget
        self.calls=0
        self.hits=0
        self.last=0.0

    def get(self,endpoint,params=None):
        params={**(params or {}),"fmt":"json"}
        url=API+endpoint.lstrip("/")+"?"+urllib.parse.urlencode(sorted(params.items()))
        path=self.cache/(hashlib.sha256(url.encode()).hexdigest()+".json")
        if path.is_file():
            self.hits+=1
            return json.loads(path.read_text(encoding="utf-8"))
        for attempt in range(4):
            if self.budget and self.calls>=self.budget:
                raise RequestBudget("Limite de requisicoes desta execucao atingido.")
            time.sleep(max(0,self.interval-(time.monotonic()-self.last)))
            self.last=time.monotonic()
            self.calls+=1
            try:
                request=urllib.request.Request(url,headers={"User-Agent":USER_AGENT,"Accept":"application/json"})
                with urllib.request.urlopen(request,timeout=30) as response:
                    data=json.load(response)
                temporary=path.with_suffix(".tmp")
                temporary.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
                temporary.replace(path)
                return data
            except urllib.error.HTTPError as exc:
                if exc.code==404:
                    return None
                if exc.code not in (429,500,502,503,504):
                    raise APIError(f"MusicBrainz HTTP {exc.code}; consulta {endpoint}.") from exc
                retry=exc.headers.get("Retry-After","")
                wait=max(2**attempt,float(retry) if retry.isdigit() else 0)
                if wait>60:
                    raise APIError(f"API pediu espera de {int(wait)} segundos. Retome mais tarde.") from exc
            except (OSError,ValueError) as exc:
                wait=2**attempt
                if attempt==3:
                    raise APIError(f"Falha de conexao com MusicBrainz: {type(exc).__name__}.") from exc
            if attempt==3:
                raise APIError("MusicBrainz indisponivel apos quatro tentativas; cache preservado.")
            print(f"API temporariamente indisponivel; nova tentativa em {wait:.0f}s.",flush=True)
            time.sleep(wait)


def source_connection(path):
    if not path.is_file():
        raise ValueError(f"Base nao encontrada: {path}")
    wal=Path(str(path)+"-wal")
    if wal.exists() and wal.stat().st_size:
        raise ValueError("A base de origem tem WAL ativo. Termine a extracao antes do enriquecimento.")
    conn=sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def source_fingerprint(path):
    return {"caminho":str(path),"bytes":path.stat().st_size,"mtime_ns":path.stat().st_mtime_ns,"versao":VERSION}


def output_connection(path):
    conn=sqlite3.connect(path)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS estado (chave TEXT PRIMARY KEY,valor TEXT);
        CREATE TABLE IF NOT EXISTS artistas (
            artista_ref TEXT PRIMARY KEY,nome TEXT,mbids TEXT,status TEXT DEFAULT 'pendente',
            generos TEXT DEFAULT '[]',mensagem TEXT,atualizado_em TEXT);
        CREATE TABLE IF NOT EXISTS musicas (
            musica_id TEXT PRIMARY KEY,track_id INTEGER,lyrics_id INTEGER,titulo TEXT,
            titulo_base TEXT,artista_ref TEXT,artista TEXT,album_lrclib TEXT,duracao REAL,
            status TEXT DEFAULT 'pendente',mbid_gravacao TEXT,titulo_musicbrainz TEXT,
            data_lancamento TEXT,ano_lancamento INTEGER,decada INTEGER,precisao_data TEXT,
            tipo_data TEXT,metodo_correspondencia TEXT,similaridade_titulo REAL,
            diferenca_duracao_seg REAL,generos_artista TEXT DEFAULT '[]',
            generos_gravacao TEXT DEFAULT '[]',generos_usados TEXT DEFAULT '[]',
            nivel_genero TEXT,fonte_data TEXT,fonte_genero TEXT,quantidade_candidatos INTEGER,
            candidatos_json TEXT,medley INTEGER DEFAULT 0,atualizado_em TEXT);
        CREATE INDEX IF NOT EXISTS idx_metadata_artist ON musicas(artista_ref);
        CREATE TABLE IF NOT EXISTS variantes (
            track_id INTEGER PRIMARY KEY,musica_id TEXT,titulo TEXT,duracao REAL,album TEXT);
        CREATE INDEX IF NOT EXISTS idx_variantes_musica ON variantes(musica_id);
        CREATE VIEW IF NOT EXISTS base_temporal_unica AS
            SELECT m.* FROM musicas m JOIN (
                SELECT musica_id,ROW_NUMBER() OVER (
                    PARTITION BY artista_ref,mbid_gravacao
                    ORDER BY similaridade_titulo DESC,
                        CASE WHEN diferenca_duracao_seg IS NULL THEN 1 ELSE 0 END,
                        diferenca_duracao_seg,musica_id) ordem
                FROM musicas WHERE status='encontrada_com_data'
            ) r USING(musica_id) WHERE r.ordem=1;
    """)
    return conn


def initialize(source,output,path):
    fingerprint=source_fingerprint(path)
    stored=output.execute("SELECT valor FROM estado WHERE chave='origem'").fetchone()
    if stored:
        if json.loads(stored[0])!=fingerprint:
            raise ValueError("Origem ou criterio mudou. Escolha outra pasta de saida.")
        return
    original=source.execute("SELECT valor FROM estado WHERE chave='execucao'").fetchone()
    if not original or json.loads(original[0]).get("status")!="concluido":
        raise ValueError("A extracao brasileira precisa estar concluida.")
    print("Preparando metadados de todas as musicas e mapa de versoes...",flush=True)
    with output:
        for row in source.execute("""SELECT musica_id,track_id,lyrics_id,titulo,titulo_base,artista_ref,
            artista_canonico,album,duracao,mbids FROM base_brasileira"""):
            output.execute("INSERT INTO musicas(musica_id,track_id,lyrics_id,titulo,titulo_base,artista_ref,artista,album_lrclib,duracao,medley) VALUES (?,?,?,?,?,?,?,?,?,?)",
                tuple(row)[:9]+(int(bool(re.search(r"\s[/|]\s",row["titulo"] or ""))),))
            output.execute("INSERT OR IGNORE INTO artistas(artista_ref,nome,mbids) VALUES (?,?,?)",
                (row["artista_ref"],row["artista_canonico"],row["mbids"]))
        cursor=source.execute("""SELECT p.track_id,p.grupo_id,p.titulo,p.duracao,p.album FROM portugues p
            JOIN musicas m ON p.grupo_id=m.grupo_id WHERE m.conflito_letra=0 AND p.origem_status='br_referencia'""")
        output.executemany("INSERT INTO variantes VALUES (?,?,?,?,?)",cursor)
        output.execute("INSERT INTO estado VALUES ('origem',?)",(json.dumps(fingerprint),))
        output.execute("INSERT INTO estado VALUES ('iniciado_em',?)",(now(),))


def artist_search(api,name):
    escaped=name.replace('\\','\\\\').replace('"','\\"')
    data=api.get("artist",{"query":f'artist:"{escaped}" AND country:BR',"limit":10})
    found=[]
    for item in (data or {}).get("artists",[]):
        keys={normalized(item["name"]),*(normalized(a["name"]) for a in item.get("aliases",[]))}
        if normalized(name) in keys and item.get("country")=="BR":
            found.append(item["id"])
    return sorted(set(found))


def catalog_for_artist(api,mbids):
    recordings={}
    artist_genres=set()
    resolved=[]
    for mbid in mbids:
        metadata=api.get("artist/"+mbid,{"inc":"genres+aliases"})
        if metadata is None:
            continue
        actual=metadata["id"]
        if actual in resolved:
            continue
        resolved.append(actual)
        artist_genres.update(genres(metadata))
        offset=0
        expected=None
        while expected is None or offset<expected:
            data=api.get("recording",{"artist":actual,"inc":"artist-credits+genres","limit":100,"offset":offset})
            if data is None:
                raise APIError("Catalogo de gravacoes retornou 404 inesperado.")
            expected=data["recording-count"]
            page=data.get("recordings",[])
            if not page and offset<expected:
                raise APIError("Pagina vazia antes do fim do catalogo.")
            for item in page:
                credit={credit.get("artist",{}).get("id") for credit in item.get("artist-credit",[]) if isinstance(credit,dict)}
                if actual in credit:
                    recordings[item["id"]]=item
            offset+=len(page)
            if offset and offset%1000==0:
                print(f"  Catalogo: {offset:,}/{expected:,} gravacoes.",flush=True)
    return list(recordings.values()),sorted(artist_genres),resolved


def duration_delta(recording,variants):
    length=recording.get("length")
    if not isinstance(length,(int,float)) or length<=0:
        return None
    durations=[float(v["duracao"]) for v in variants if isinstance(v["duracao"],(int,float)) and v["duracao"]>0]
    return min((abs(length/1000-value) for value in durations),default=None)


class CatalogIndex:
    def __init__(self,recordings,artist):
        self.by_title=defaultdict(list)
        for item in recordings:
            key=title_key(item.get("title",""),artist)
            if key:
                self.by_title[key].append(item)

    def match(self,row,variants):
        keys={title_key(v["titulo"],row["artista"]) for v in variants}
        keys.update((title_key(row["titulo"],row["artista"]),title_key(row["titulo_base"],row["artista"])))
        keys.discard("")
        exact={item["id"]:item for key in keys for item in self.by_title.get(key,[])}
        scored=[]
        method="titulo_artista_exatos"
        if exact:
            for item in exact.values():
                delta=duration_delta(item,variants)
                generic=title_key(item["title"],row["artista"]) in GENERIC
                accepted=not generic or delta is not None and delta<=5
                scored.append((item,1.0,delta,accepted))
        else:
            method="titulo_aproximado_artista_exato"
            close={key for source_key in keys for key in get_close_matches(source_key,self.by_title,n=5,cutoff=.82)}
            for key in close:
                score=max(SequenceMatcher(None,source_key,key).ratio() for source_key in keys)
                for item in self.by_title[key]:
                    delta=duration_delta(item,variants)
                    accepted=delta is not None and ((score>=.92 and delta<=10) or (score>=.88 and delta<=2 and min(map(len,keys))>=5))
                    scored.append((item,score,delta,accepted))
            # Nomes parecidos de obras distintas ficam para revisao.
            titles=sorted({(score,title_key(item["title"],row["artista"])) for item,score,_,ok in scored if ok},reverse=True)
            if len(titles)>1 and titles[0][0]-titles[1][0]<.03:
                scored=[(item,score,delta,False) for item,score,delta,_ in scored]
        if not scored:
            return {"status":"nao_encontrada","quantidade_candidatos":0,"candidatos_json":"[]"}
        accepted=[candidate for candidate in scored if candidate[3]]
        # A unidade da base agrupa versoes: escolhe o menor ano conhecido entre
        # as gravacoes aceitas para aquele titulo e artista, preservando o ID.
        dated=[candidate for candidate in accepted if valid_date(candidate[0].get("first-release-date"))]
        if dated:
            best=min(dated,key=lambda candidate:(valid_date(candidate[0]["first-release-date"])["ordem"],-candidate[1],candidate[2] if candidate[2] is not None else 1e9,candidate[0]["id"]))
            status="encontrada_com_data"
        elif accepted:
            best=max(accepted,key=lambda candidate:(candidate[1],-(candidate[2] if candidate[2] is not None else 1e9)))
            status="encontrada_sem_data"
        else:
            best=max(scored,key=lambda candidate:(candidate[1],-(candidate[2] if candidate[2] is not None else 1e9)))
            status="revisar_correspondencia"
        item,score,delta,_=best
        known=valid_date(item.get("first-release-date")) if accepted else None
        evidence=sorted(scored,key=lambda candidate:(candidate[3],candidate[1]),reverse=True)[:5]
        return {"status":status,"mbid_gravacao":item["id"],"titulo_musicbrainz":item["title"],
            "data_lancamento":known["valor"] if known else None,"ano_lancamento":known["ano"] if known else None,
            "decada":known["ano"]//10*10 if known else None,"precisao_data":known["precisao"] if known else None,
            "tipo_data":"primeiro_lancamento_conhecido_gravacao" if known else None,
            "metodo_correspondencia":method,"similaridade_titulo":score,"diferenca_duracao_seg":delta,
            "generos_gravacao":json.dumps(genres(item),ensure_ascii=False) if accepted else "[]",
            "fonte_data":"https://musicbrainz.org/recording/"+item["id"] if known else None,
            "quantidade_candidatos":len(scored),"candidatos_json":json.dumps([
                {"id":r["id"],"titulo":r["title"],"score_titulo":s,"delta_seg":d,
                 "data":r.get("first-release-date"),"aceito":ok} for r,s,d,ok in evidence],ensure_ascii=False)}


def process_artist(api,output,artist):
    mbids=json.loads(artist["mbids"])
    if not mbids:
        matches=artist_search(api,artist["nome"])
        if len(matches)!=1:
            status="artista_ambiguo" if matches else "sem_id_artista"
            with output:
                clear_metadata(output,artist["artista_ref"])
                output.execute("UPDATE musicas SET status=?,atualizado_em=? WHERE artista_ref=?",(status,now(),artist["artista_ref"]))
                output.execute("UPDATE artistas SET status=?,mensagem=?,atualizado_em=? WHERE artista_ref=?",
                    (status,"Busca de nome sem identidade unica.",now(),artist["artista_ref"]))
            return
        mbids=matches
    recordings,artist_genres,resolved=catalog_for_artist(api,mbids)
    index=CatalogIndex(recordings,artist["nome"])
    all_variants=defaultdict(list)
    for variant in output.execute("SELECT v.* FROM variantes v JOIN musicas m USING(musica_id) WHERE m.artista_ref=?",(artist["artista_ref"],)):
        all_variants[variant["musica_id"]].append(dict(variant))
    rows=output.execute("SELECT * FROM musicas WHERE artista_ref=?",(artist["artista_ref"],)).fetchall()
    with output:
        clear_metadata(output,artist["artista_ref"])
        for row in rows:
            result=index.match(row,all_variants[row["musica_id"]])
            if not resolved:
                result["status"]="catalogo_artista_indisponivel"
            song_genres=json.loads(result.get("generos_gravacao","[]"))
            used=song_genres or artist_genres
            result.update({"generos_artista":json.dumps(artist_genres,ensure_ascii=False),
                "generos_usados":json.dumps(used,ensure_ascii=False),
                "nivel_genero":"gravacao" if song_genres else "artista" if artist_genres else None,
                "fonte_genero":("https://musicbrainz.org/recording/"+result["mbid_gravacao"]) if song_genres else " | ".join("https://musicbrainz.org/artist/"+identifier for identifier in resolved) if artist_genres else None,
                "atualizado_em":now()})
            columns=list(result)
            output.execute("UPDATE musicas SET "+",".join(column+"=?" for column in columns)+" WHERE musica_id=?",
                           [result[column] for column in columns]+[row["musica_id"]])
        output.execute("UPDATE artistas SET status='concluido',generos=?,mbids=?,mensagem=?,atualizado_em=? WHERE artista_ref=?",
            (json.dumps(artist_genres,ensure_ascii=False),json.dumps(resolved),f"{len(recordings)} gravacoes no catalogo.",now(),artist["artista_ref"]))


def clear_metadata(output,artist_ref):
    # Reprocessar nunca pode deixar datas antigas em uma correspondencia rejeitada.
    fields=("mbid_gravacao","titulo_musicbrainz","data_lancamento","ano_lancamento","decada",
            "precisao_data","tipo_data","metodo_correspondencia","similaridade_titulo",
            "diferenca_duracao_seg","nivel_genero","fonte_data","fonte_genero","quantidade_candidatos")
    output.execute("UPDATE musicas SET "+",".join(field+"=NULL" for field in fields)+
                   ",generos_artista='[]',generos_gravacao='[]',generos_usados='[]',candidatos_json='[]' WHERE artista_ref=?",(artist_ref,))


def summary(output,folder,api=None):
    counts={row[0]:row[1] for row in output.execute("SELECT status,count(*) FROM musicas GROUP BY status")}
    artists={row[0]:row[1] for row in output.execute("SELECT status,count(*) FROM artistas GROUP BY status")}
    value={"atualizado_em":now(),"total_musicas":sum(counts.values()),"musicas_por_status":counts,
        "artistas_por_status":artists,"com_data":output.execute("SELECT count(*) FROM musicas WHERE ano_lancamento IS NOT NULL").fetchone()[0],
        "com_genero":output.execute("SELECT count(*) FROM musicas WHERE generos_usados!='[]'").fetchone()[0],
        "com_data_sem_repeticao_catalogo":output.execute("SELECT count(*) FROM base_temporal_unica").fetchone()[0],
        "todos_preservados":True,"fonte":"MusicBrainz",
        "criterio_data":"Menor data conhecida entre gravacoes aceitas por titulo e artista; nao e data de composicao.",
        "status":"concluido" if not artists.get("pendente",0) else "parcial"}
    if api:
        value.update({"requisicoes_nesta_execucao":api.calls,"respostas_cache_nesta_execucao":api.hits})
    if folder:
        temp=folder/"resumo.json.tmp"
        temp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        temp.replace(folder/"resumo.json")
    return value


def export_csv(output,folder):
    cursor=output.execute("SELECT * FROM musicas ORDER BY artista,titulo")
    temp=folder/"metadados_musicbrainz.csv.tmp"
    with temp.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream,delimiter=";")
        writer.writerow([column[0] for column in cursor.description])
        writer.writerows(cursor)
    temp.replace(folder/"metadados_musicbrainz.csv")
    cursor=output.execute("SELECT decada,count(*) musicas FROM musicas WHERE ano_lancamento IS NOT NULL GROUP BY decada ORDER BY decada")
    with (folder/"cobertura_por_decada.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream,delimiter=";");writer.writerow(("decada","musicas_com_data"));writer.writerows(cursor)
    cursor=output.execute("""SELECT a.nome,a.status,count(*) total_musicas,
        sum(m.ano_lancamento IS NOT NULL) com_data,sum(m.generos_usados!='[]') com_genero,
        sum(m.status='revisar_correspondencia') revisar_correspondencia
        FROM artistas a JOIN musicas m USING(artista_ref) GROUP BY a.artista_ref ORDER BY total_musicas DESC,a.nome""")
    with (folder/"cobertura_por_artista.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream,delimiter=";")
        writer.writerow([column[0] for column in cursor.description]);writer.writerows(cursor)
    cursor=output.execute("SELECT * FROM base_temporal_unica ORDER BY artista,titulo")
    with (folder/"base_temporal_unica.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream,delimiter=";")
        writer.writerow([column[0] for column in cursor.description]);writer.writerows(cursor)


def export_dataset(source,output,folder,temporal=False):
    """Uma linha por registro, inclusive pendentes; letras somente da origem LRCLIB."""
    name="dataset_temporal_unico.jsonl.gz" if temporal else "dataset_letras_metadados.jsonl.gz"
    temp=folder/(name+".tmp")
    with gzip.open(temp,"wt",encoding="utf-8") as stream:
        for row in output.execute("SELECT * FROM "+("base_temporal_unica" if temporal else "musicas")+" ORDER BY musica_id"):
            value=dict(row)
            lyric=source.execute("SELECT letra,texto_sha256 FROM portugues WHERE track_id=?",(row["track_id"],)).fetchone()
            if not lyric:
                raise ValueError("ID da letra ausente na base de origem.")
            value.update({"letra":lyric[0],"letra_sha256":lyric[1],"fonte_letra":"LRCLIB","fonte_metadados":"MusicBrainz"})
            for key in ("generos_artista","generos_gravacao","generos_usados","candidatos_json"):
                value[key]=json.loads(value[key] or "[]")
            stream.write(json.dumps(value,ensure_ascii=False)+"\n")
    temp.replace(folder/name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco",type=Path,default=ROOT/"resultados_brasileiros/base_brasileira.sqlite3")
    parser.add_argument("--saida",type=Path,default=ROOT/"resultados_musicbrainz")
    parser.add_argument("--limite-artistas",type=int,default=0,help="Novos artistas nesta execucao; 0=todos.")
    parser.add_argument("--limite-requisicoes",type=int,default=0)
    parser.add_argument("--artista",action="append",help="Nome canonico exato; pode repetir para varios artistas.")
    parser.add_argument("--reprocessar",action="store_true",help="Refaz as correspondencias selecionadas usando o cache.")
    parser.add_argument("--resumo",action="store_true")
    parser.add_argument("--exportar",action="store_true",help="Regera CSVs sem chamar a API.")
    parser.add_argument("--exportar-dataset",action="store_true",help="Exporta JSONL.gz com todas as letras e metadados, sem API.")
    parser.add_argument("--exportar-temporal",action="store_true",help="Exporta letras datadas, sem repetir artista/gravacao no catalogo.")
    args=parser.parse_args()
    if args.limite_artistas<0 or args.limite_requisicoes<0:
        parser.error("Limites precisam ser >=0.")
    args.banco=args.banco.resolve()
    folder=args.saida.resolve()
    db_path=folder/"metadados.sqlite3"
    if args.resumo or args.exportar or args.exportar_dataset or args.exportar_temporal:
        if not db_path.is_file():
            parser.error("Ainda nao existem resultados nesta pasta.")
        with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True)) as output:
            output.row_factory=sqlite3.Row
            print(json.dumps(summary(output,None),ensure_ascii=False,indent=2))
            if args.exportar:
                export_csv(output,folder)
            if args.exportar_dataset or args.exportar_temporal:
                with closing(source_connection(args.banco)) as source:
                    stored=output.execute("SELECT valor FROM estado WHERE chave='origem'").fetchone()
                    if not stored or json.loads(stored[0])!=source_fingerprint(args.banco):
                        raise ValueError("Base de origem diferente da usada no enriquecimento.")
                    export_dataset(source,output,folder,temporal=args.exportar_temporal)
        return 0
    folder.mkdir(parents=True,exist_ok=True)
    with closing(source_connection(args.banco)) as source,closing(output_connection(db_path)) as output:
        initialize(source,output,args.banco)
        api=MusicBrainz(folder/"cache",budget=args.limite_requisicoes)
        sql="SELECT a.*,count(m.musica_id) quantidade FROM artistas a JOIN musicas m USING(artista_ref) WHERE "+("1=1" if args.reprocessar else "a.status='pendente'")
        params=[]
        if args.artista:
            sql+=" AND a.nome COLLATE NOCASE IN ("+",".join("?" for _ in args.artista)+")";params.extend(args.artista)
        sql+=" GROUP BY a.artista_ref ORDER BY quantidade DESC,a.nome"
        if args.limite_artistas:
            sql+=" LIMIT ?";params.append(args.limite_artistas)
        artists=output.execute(sql,params).fetchall()
        print(f"Artistas para esta execucao: {len(artists):,}. API com limite de uma chamada por segundo.",flush=True)
        try:
            for number,artist in enumerate(artists,1):
                print(f"[{number}/{len(artists)}] {artist['nome']}: {artist['quantidade']} musicas.",flush=True)
                process_artist(api,output,artist)
                report=summary(output,folder,api)
                print(f"Com data: {report['com_data']:,} | com genero: {report['com_genero']:,} | chamadas: {api.calls:,}",flush=True)
        except (KeyboardInterrupt,RequestBudget,APIError) as exc:
            print(f"\nPausado: {str(exc) or 'interrupcao solicitada'}. Repita o comando para retomar.",flush=True)
        report=summary(output,folder,api)
        print("Exportando todas as musicas, inclusive as pendentes...",flush=True)
        export_csv(output,folder)
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
        print(f"Consulte: {folder}",flush=True)
    return 0


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError,ValueError,sqlite3.Error) as exc:
        print(f"ERRO: {exc}",file=sys.stderr)
        sys.exit(1)
