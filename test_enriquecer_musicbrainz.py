from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import enriquecer_musicbrainz as app


def recording(identifier,title,first_date,length=180000,artist="a1",genre=None):
    return {"id":identifier,"title":title,"length":length,"first-release-date":first_date,
            "artist-credit":[{"artist":{"id":artist}}],"genres":genre or []}


class FakeAPI:
    def __init__(self):
        self.calls=[]

    def get(self,endpoint,params=None):
        self.calls.append((endpoint,params))
        if endpoint=="artist/a1":
            return {"id":"a1","genres":[{"name":"mpb","count":2}]}
        if endpoint=="recording":
            rows=[recording("r1","Canção da Manhã","1980"),
                  recording("r2","Canção da Manhã (Ao Vivo)","2004-06-01",210000),
                  recording("r3","Sem data",None),
                  recording("errado","Canção da Manhã","1970",artist="outra-identidade")]
            offset=params["offset"]
            return {"recording-count":len(rows),"recordings":rows[offset:offset+2]}
        if endpoint=="artist":
            return {"artists":[{"id":"b1","name":"Outro Artista","country":"BR"},
                                {"id":"b2","name":"Outro Artista","country":"BR"}]}
        raise AssertionError((endpoint,params))


class MetadataTest(unittest.TestCase):
    def test_dates_and_titles(self):
        self.assertEqual(app.valid_date("1980")["precisao"],"year")
        self.assertEqual(app.valid_date("1980-06")["valor"],"1980-06")
        self.assertEqual(app.valid_date("1980-06-15")["precisao"],"day")
        for value in (None,"0000","1980-13","1980-02-30","1980-00-00","198x"):
            self.assertIsNone(app.valid_date(value))
        self.assertEqual(app.title_key("18. Deus Abençoe As Crianças"),"deus abencoe as criancas")
        self.assertEqual(app.title_key("MC Marks - Casal Bem Louco (Clipe Oficial) Lançamento 2018 / Verão 2019","MC Marks"),"casal bem louco")
        self.assertEqual(app.title_key("Anjo da Guarda - 2004 Digital Remaster"),"anjo da guarda")
        self.assertEqual(app.title_key("Você (Part. Nara Leão)"),"voce")
        self.assertEqual(app.title_key("Gema / Purificar o Subaé"),"gema purificar o subae")
        self.assertEqual(app.title_key("08- TOTALMENTE SEU"),"totalmente seu")
        self.assertEqual(app.title_key("Ainda Lembro (1991)"),"ainda lembro")
        self.assertEqual(app.title_key("065 Marisa Monte - Gentileza","Marisa Monte"),"gentileza")
        self.assertEqual(app.title_key("Marisa Monte / Perdoa, meu amor","Marisa Monte"),"perdoa meu amor")
        self.assertEqual(app.title_key("Nunca mais ( com João Donato )"),"nunca mais")

    def test_fuzzy_ambiguity_and_generic_titles(self):
        row={"titulo":"cancao da minha vida","titulo_base":"cancao da minha vida","artista":"Teste"}
        variants=[{"titulo":row["titulo"],"duracao":180}]
        index=app.CatalogIndex([recording("x","cancao da minha vinda","1990"),
                                recording("y","cancao da minha ida","2000")],"Teste")
        found=index.match(row,variants)
        self.assertEqual(found["status"],"revisar_correspondencia")
        self.assertIsNone(found["ano_lancamento"])
        row.update(titulo="Intro",titulo_base="intro")
        found=app.CatalogIndex([recording("i","Intro","1990",10000)],"Teste").match(row,[{"titulo":"Intro","duracao":180}])
        self.assertEqual(found["status"],"revisar_correspondencia")
        row.update(titulo="Caada",titulo_base="caada")
        found=app.CatalogIndex([recording("c","Caçada","1986-12",180500)],"Teste").match(row,[{"titulo":"Caada","duracao":180}])
        self.assertEqual(found["status"],"encontrada_com_data")
        self.assertEqual(found["data_lancamento"],"1986-12")

    def test_end_to_end_keeps_every_row_and_resumes(self):
        temporary=app.ROOT/".tmp"
        temporary.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temporary) as name:
            folder=Path(name)
            source_path=folder/"origem.sqlite3"
            with closing(sqlite3.connect(source_path)) as source,source:
                source.executescript("""
                    CREATE TABLE estado(chave TEXT PRIMARY KEY,valor TEXT);
                    INSERT INTO estado VALUES ('execucao','{"status":"concluido"}');
                    CREATE TABLE musicas(grupo_id TEXT PRIMARY KEY,conflito_letra INTEGER);
                    CREATE TABLE portugues(track_id INTEGER PRIMARY KEY,grupo_id TEXT,titulo TEXT,
                        duracao REAL,album TEXT,origem_status TEXT,letra TEXT,texto_sha256 TEXT);
                    CREATE TABLE base_brasileira(musica_id TEXT,track_id INTEGER,lyrics_id INTEGER,
                        titulo TEXT,titulo_base TEXT,artista_ref TEXT,artista_canonico TEXT,
                        album TEXT,duracao REAL,mbids TEXT);
                """)
                for ident,title in enumerate(("Canção da Manhã","Sem Cadastro","Sem data","Outra Música"),1):
                    group="m"+str(ident)
                    artist="A" if ident<4 else "B"
                    artist_name="Artista Teste" if ident<4 else "Outro Artista"
                    mbids='["a1"]' if ident<4 else '[]'
                    source.execute("INSERT INTO musicas VALUES (?,0)",(group,))
                    source.execute("INSERT INTO portugues VALUES (?,?,?,180,'Album','br_referencia','letra de teste','hash')",(ident,group,title))
                    source.execute("INSERT INTO base_brasileira VALUES (?,?,?, ?,?,?,?,'Album',180,?)",(group,ident,ident+100,title,app.title_key(title),artist,artist_name,mbids))
                source.execute("INSERT INTO portugues VALUES (10,'m1','Canção da Manhã (Ao Vivo)',210,'Ao Vivo','br_referencia','letra de teste','hash')")
            before=(source_path.stat().st_size,source_path.stat().st_mtime_ns)
            with closing(app.source_connection(source_path.resolve())) as source,closing(app.output_connection(folder/"saida.sqlite3")) as output:
                app.initialize(source,output,source_path.resolve())
                api=FakeAPI()
                artist=output.execute("SELECT * FROM artistas WHERE artista_ref='A'").fetchone()
                app.process_artist(api,output,artist)
                found=output.execute("SELECT * FROM musicas WHERE musica_id='m1'").fetchone()
                self.assertEqual(found["status"],"encontrada_com_data")
                self.assertEqual(found["data_lancamento"],"1980")
                self.assertEqual(found["mbid_gravacao"],"r1")  # Outra identidade e data 1970 nao entram.
                self.assertEqual(found["precisao_data"],"year")
                self.assertEqual(json.loads(found["generos_usados"]),["mpb"])
                self.assertEqual(output.execute("SELECT status FROM musicas WHERE musica_id='m2'").fetchone()[0],"nao_encontrada")
                self.assertEqual(output.execute("SELECT status FROM musicas WHERE musica_id='m3'").fetchone()[0],"encontrada_sem_data")
                self.assertEqual(output.execute("SELECT count(*) FROM musicas").fetchone()[0],4)
                app.initialize(source,output,source_path.resolve())
                remaining=output.execute("SELECT * FROM artistas WHERE status='pendente'").fetchall()
                self.assertEqual(len(remaining),1)
                app.process_artist(api,output,remaining[0])
                self.assertEqual(output.execute("SELECT status FROM musicas WHERE musica_id='m4'").fetchone()[0],"artista_ambiguo")
                report=app.summary(output,None)
                self.assertEqual(report["total_musicas"],4)
                self.assertEqual(report["com_data"],1)
                self.assertEqual(report["status"],"concluido")
                app.export_csv(output,folder)
                app.export_dataset(source,output,folder)
                app.export_dataset(source,output,folder,temporal=True)
                with gzip.open(folder/"dataset_temporal_unico.jsonl.gz","rt",encoding="utf-8") as stream:
                    self.assertEqual(len(list(stream)),1)
                original_get=api.get
                with patch.object(api,"get",side_effect=lambda endpoint,params=None: {"recording-count":0,"recordings":[]} if endpoint=="recording" else original_get(endpoint,params)):
                    app.process_artist(api,output,artist)
                self.assertIsNone(output.execute("SELECT ano_lancamento FROM musicas WHERE musica_id='m1'").fetchone()[0])
            with gzip.open(folder/"dataset_letras_metadados.jsonl.gz","rt",encoding="utf-8") as stream:
                rows=[json.loads(line) for line in stream]
                self.assertEqual(len(rows),4)
                self.assertTrue(all(row["letra"]=="letra de teste" for row in rows))
            self.assertEqual(before,(source_path.stat().st_size,source_path.stat().st_mtime_ns))

    def test_http_cache_and_request_budget(self):
        temporary=app.ROOT/".tmp"
        temporary.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temporary) as name:
            api=app.MusicBrainz(name,budget=1)
            from io import BytesIO
            with patch.object(app.urllib.request,"urlopen",return_value=BytesIO(b'{"id":"a1"}')) as http:
                self.assertEqual(api.get("artist/a1"),{"id":"a1"})
                self.assertEqual(api.get("artist/a1"),{"id":"a1"})
                self.assertEqual(http.call_count,1)
                with self.assertRaises(app.RequestBudget):
                    api.get("artist/a2")
            self.assertEqual(api.hits,1)

    def test_temporal_view_groups_catalog_ids_without_removing_source_rows(self):
        with closing(app.output_connection(":memory:")) as output,output:
            output.executemany("INSERT INTO musicas(musica_id,artista_ref,mbid_gravacao,ano_lancamento,status,similaridade_titulo) VALUES (?,?,?,1980,'encontrada_com_data',?)",[
                ("a","artista1","gravacao1",1.0),("b","artista1","gravacao1",.93),
                ("c","artista2","gravacao1",1.0)])
            self.assertEqual(output.execute("SELECT count(*) FROM musicas").fetchone()[0],3)
            self.assertEqual(output.execute("SELECT count(*) FROM base_temporal_unica").fetchone()[0],2)
            self.assertIsNone(output.execute("SELECT musica_id FROM base_temporal_unica WHERE musica_id='b'").fetchone())


if __name__=="__main__":
    unittest.main()
