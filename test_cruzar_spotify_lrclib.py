import contextlib
import csv
import gzip
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from cruzar_spotify_lrclib import Candidate, Index, run, sample_rows


def candidate(track_id=1, group="g1", title="Canção", artist="João", canonical="João", ref="a1", duration=200, text_hash="h1"):
    return Candidate(track_id, track_id+100, group, title, artist, canonical, ref, duration, text_hash, .99, 100)


def track(ident="s1", artist="João", title="Canção", duration="200000", year="2005", genre="samba", popularity="20"):
    return {"":ident, "artist_name":artist, "track_name":title, "track_id":ident,
            "duration_ms":duration, "year":year, "genre":genre, "popularity":popularity}


class MatchTests(unittest.TestCase):
    def test_artist_title_and_duration_units(self):
        index=Index()
        index.add(candidate(artist="João de Souza",canonical="João Souza"))
        match, chosen=index.match(track(artist=" JOÃO SOUZA ",title="  CANÇÃO  ",duration="205000"),5)
        self.assertEqual(match["status_match"],"encontrada")
        self.assertEqual(match["metodo_match"],"caixa_espacos")
        self.assertEqual(match["diferenca_duracao_seg"],5)
        self.assertEqual(chosen.track_id,1)
        match,_=index.match(track(artist="Joao de Souza",title="Cancao"),5)
        self.assertEqual(match["metodo_match"],"acentos_pontuacao")
        self.assertEqual(match["status_match"],"encontrada")

    def test_version_words_are_not_discarded(self):
        index=Index()
        index.add(candidate(title="Canção (Ao Vivo)"))
        match,_=index.match(track(title="Cancao - Ao Vivo"),5)
        self.assertEqual(match["status_match"],"encontrada")
        for title in ("Canção","Canção Remix","Canção Medley"):
            with self.subTest(title=title):
                match,_=index.match(track(title=title),5)
                self.assertEqual(match["status_match"],"sem_titulo_no_recorte")

    def test_duration_review_and_missing_artist(self):
        index=Index()
        index.add(candidate())
        for duration in ("", "nan", "-1", "205001"):
            with self.subTest(duration=duration):
                match,chosen=index.match(track(duration=duration),5)
                self.assertEqual(match["status_match"],"revisar_duracao")
                self.assertIsNone(match["lrclib_track_id"])
                self.assertIsNone(chosen)
        match,_=index.match(track(artist="Outro artista"),5)
        self.assertEqual(match["status_match"],"sem_artista_no_recorte")

    def test_competing_groups_are_reviewed(self):
        index=Index()
        index.add(candidate(track_id=1,group="g1",duration=200))
        index.add(candidate(track_id=2,group="g1",duration=201))
        match,chosen=index.match(track(duration="201100"),5)
        self.assertEqual(chosen.track_id,2)
        self.assertEqual(match["qtd_grupos_compativeis"],1)
        index.add(candidate(track_id=3,group="g2",duration=204))
        match,chosen=index.match(track(duration="201100"),5)
        self.assertEqual(match["status_match"],"revisar_multiplos_grupos")
        self.assertEqual(match["qtd_grupos_compativeis"],2)
        self.assertIsNone(chosen)
        self.assertIsNone(match["musica_id_lrclib"])

    def test_reservoir_is_repeatable_and_keeps_input_order(self):
        rows=[{"index":i} for i in range(100)]
        first,total=sample_rows(iter(rows),10,123)
        second,_=sample_rows(iter(rows),10,123)
        self.assertEqual(total,100)
        self.assertEqual(first,second)
        self.assertEqual(len(first),10)
        self.assertEqual(first,sorted(first,key=lambda row:row["index"]))


class EndToEndTests(unittest.TestCase):
    def test_source_versions_unique_texts_and_traceability(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/"source.sqlite3"
            incoming=root/"spotify.csv"
            with contextlib.closing(sqlite3.connect(source)) as conn, conn:
                conn.executescript("""
                    CREATE TABLE estado(chave TEXT PRIMARY KEY,valor TEXT);
                    CREATE TABLE artistas_referencia(id TEXT PRIMARY KEY,nome TEXT);
                    CREATE TABLE musicas(grupo_id TEXT PRIMARY KEY,conflito_letra INTEGER);
                    CREATE TABLE portugues(track_id INTEGER PRIMARY KEY,lyrics_id INTEGER,grupo_id TEXT,
                      titulo TEXT,artista TEXT,artista_ref TEXT,duracao REAL,texto_sha256 TEXT,
                      score_letra REAL,palavras INTEGER,origem_status TEXT,letra TEXT);
                """)
                conn.execute("INSERT INTO estado VALUES('execucao',?)",(json.dumps({"status":"concluido"}),))
                conn.executemany("INSERT INTO artistas_referencia VALUES(?,?)",[("a1","João"),("a2","Maria")])
                conn.executemany("INSERT INTO musicas VALUES(?,?)",[("g1",0),("g2",0),("g3",1),("g4",0)])
                versions=[
                    (1,101,"g1","Canção","João","a1",200,"h1",.99,100,"br_referencia","Primeira linha\nSegunda; linha"),
                    (2,102,"g1","Canção","João","a1",210,"h2",.99,100,"br_referencia","Outra versao\nCom outra linha"),
                    (3,103,"g2","Outra","Maria","a2",180,"h1",.99,100,"br_referencia","Primeira linha\nSegunda; linha"),
                    (4,104,"g3","Conflito","João","a1",200,"h2",.99,100,"br_referencia","Texto conflitante"),
                    (5,105,"g4","Origem incerta","João","a1",200,"h3",.99,100,"nao_resolvido","Texto de origem incerta"),
                ]
                conn.executemany("INSERT INTO portugues VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",versions)
            rows=[track("s1",title="Cancao",year="2001",genre="pop",popularity="99"),
                  track("s2",duration="210000",year="2005",genre="samba",popularity="10"),
                  track("s3",artist="Maria",title="Outra",duration="180000"),
                  track("s4",artist="Desconhecido"),track("s5",duration="240000"),
                  track("s6",title="Conflito"),track("s7",title="Origem incerta")]
            with incoming.open("w",encoding="utf-8-sig",newline="") as stream:
                writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            before=(source.read_bytes(),incoming.read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):
                result=run(incoming,source,root/"out")
            self.assertEqual(before,(source.read_bytes(),incoming.read_bytes()))
            self.assertEqual(result["linhas_processadas"],7)
            self.assertEqual(result["versoes_lrclib_indexadas"],3)
            self.assertEqual(result["contagens"],{"encontrada":3,"sem_artista_no_recorte":1,
                              "revisar_duracao":1,"sem_titulo_no_recorte":2})
            self.assertEqual(result["letras_unicas_por_artista"],3)
            self.assertEqual(result["textos_distintos_globais"],2)
            self.assertEqual(result["musicas_unicas_por_artista"],2)
            with (root/"out/correspondencias.csv").open(encoding="utf-8-sig",newline="") as stream:
                complete=list(csv.DictReader(stream,delimiter=";"))
            self.assertEqual([row["track_id"] for row in complete],[row["track_id"] for row in rows])
            self.assertEqual(complete[1]["lrclib_track_id"],"2")
            self.assertNotIn("letra",complete[0])
            self.assertEqual(complete[4]["lrclib_track_id"],"")
            with gzip.open(root/"out/musicas_unicas_por_artista.jsonl.gz","rt",encoding="utf-8") as stream:
                unique=[json.loads(line) for line in stream]
            joao=next(row for row in unique if row["artista_ref"]=="a1")
            self.assertEqual(joao["track_id"],"s2")
            self.assertEqual(joao["year"],2005)
            self.assertEqual(joao["anos_kaggle"],[2001,2005])
            self.assertEqual(joao["generos_kaggle"],["pop","samba"])
            self.assertEqual(joao["spotify_ids_reunidos"],["s1","s2"])
            self.assertEqual(joao["letra"],versions[1][-1])
            with (root/"out/musicas_unicas_por_artista.csv").open(encoding="utf-8-sig",newline="") as stream:
                unique_csv=list(csv.DictReader(stream,delimiter=";"))
            self.assertEqual(len(unique_csv),2)
            self.assertEqual(unique_csv[0]["letra"],joao["letra"])

    def test_cannot_overwrite_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with self.assertRaisesRegex(ValueError,"sobrescrever"):
                run(root/"correspondencias.csv",root/"source.sqlite3",root)


if __name__=="__main__":
    unittest.main()
