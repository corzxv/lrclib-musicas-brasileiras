import contextlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

import extrair_base_brasileira as app

PT = """Quando a noite chega eu volto para casa e encontro a minha familia.
A gente conversa sobre o trabalho e prepara a comida na cozinha.
Pela janela eu vejo as estrelas e lembro dos dias de chuva na nossa cidade.
Quero caminhar pelas ruas com voce e ouvir as historias que minha mae contava.
O tempo passa devagar enquanto eu espero uma nova manha para seguir meu caminho.
Mesmo longe eu guardo no peito a saudade dos amigos e a vontade de voltar.
""" * 3
EN = """When the evening comes I walk back home and meet my family.
We talk about our work and prepare dinner together in the kitchen.
Looking through the window I see the stars and remember the rainy days in our town.
I want to walk along the streets with you and listen to the stories my mother used to tell.
Time passes slowly while I wait for another morning to continue my journey.
Even far away I remember my friends and wish to return to the place where I grew up.
""" * 3


class BaseTest(unittest.TestCase):
    def test_version_titles(self):
        self.assertEqual(app.base_title("Anjo da Guarda - 2004 Digital Remaster"),"anjo da guarda")
        self.assertEqual(app.base_title("Minha Canção (Ao Vivo)"),"minha canção")
        self.assertEqual(app.base_title("Canção (Segunda Parte)"),"canção segunda parte")

    def test_resolve_artist(self):
        catalog = {"artistas": [
            {"id": "a", "nome": "Joao e Maria", "aliases": ["João & Maria"]},
            {"id": "b", "nome": "Nome Repetido", "aliases": []},
            {"id": "c", "nome": "Nome Repetido", "aliases": []},
        ]}
        index = app.ArtistIndex(catalog)
        self.assertEqual(index.lookup("João & Maria")[:2], ("br_referencia","a"))
        self.assertEqual(index.lookup("Joao e Maria feat. Convidado")[:2], ("br_referencia","a"))
        self.assertEqual(index.lookup("Nome Repetido")[0], "ambiguo")
        self.assertEqual(index.lookup("Madonna")[0], "nao_resolvido")

    @unittest.skipUnless((app.ROOT/"modelos/lid.176.bin").is_file(), "Requer modelo local.")
    def test_full_flow_resume_deduplicate_and_latest_version(self):
        temporary = app.ROOT/".tmp"
        temporary.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temporary) as name:
            folder = Path(name)
            source = folder/"dump.sqlite3"
            output = folder/"resultados"
            catalog = folder/"artistas.json"
            catalog.write_text(json.dumps({"artistas": [{
                "id": "teste:br", "nome": "Artista Brasileiro Teste", "aliases": [],
                "spotify_ids": [], "mbids": [], "fontes": ["fixture_de_teste"],
            }]}),encoding="utf-8")
            with contextlib.closing(sqlite3.connect(source)) as conn, conn:
                conn.executescript("""
                    CREATE TABLE tracks (id INTEGER PRIMARY KEY, name TEXT,artist_name TEXT,
                        album_name TEXT,duration REAL,last_lyrics_id INTEGER);
                    CREATE TABLE lyrics (id INTEGER PRIMARY KEY,plain_lyrics TEXT,
                        synced_lyrics TEXT,instrumental INTEGER);
                """)
                conn.executemany("INSERT INTO tracks VALUES (?,?,?,'Album',180,?)", [
                    (1,"Minha Cancao","Artista Brasileiro Teste",101),
                    (3,"Minha Cancao - Ao Vivo","Artista Brasileiro Teste",103),
                    (4,"English Title","Artista Brasileiro Teste",104),
                    (5,"Titulo em Portugues","Artista Brasileiro Teste",105),
                    (8,"Outra Cancao","Artista Desconhecido",108),
                    (9,"Instrumental","Artista Brasileiro Teste",109),
                    (10,"Sem Letra","Artista Brasileiro Teste",110),
                    (11,"Letra Curta","Artista Brasileiro Teste",111),
                ])
                conn.executemany("INSERT INTO lyrics VALUES (?,?,?,?)", [
                    (1,EN,None,0),  # Revisao antiga: nao deve entrar no lugar de 101.
                    (101,PT,None,0),(103,PT,None,0),
                    (104,"\t\n ","[00:01.00] "+PT,0),(105,EN,None,0),
                    (108,PT,None,0),(109,None,None,1),(110,None,None,0),
                    (111,"Eu vou voltar para casa amanha",None,0),
                ])
            original = (source.stat().st_size,source.stat().st_mtime_ns)
            common = ["--banco",str(source),"--saida",str(output),"--artistas",str(catalog),
                      "--processos","1","--lote","2"]

            def invoke(*args):
                with patch.object(sys,"argv",["extrair_base_brasileira.py",*common,*args]), \
                     contextlib.redirect_stdout(io.StringIO()):
                    return app.main()

            self.assertEqual(invoke("--limite","3"),0)
            state = json.loads((output/"resumo.json").read_text(encoding="utf-8"))
            self.assertEqual(state["status"],"pausado")
            self.assertEqual(state["faixas_analisadas"],3)
            report_time = (output/"resumo.json").stat().st_mtime_ns
            self.assertEqual(invoke("--resumo"),0)
            self.assertEqual(report_time,(output/"resumo.json").stat().st_mtime_ns)
            self.assertEqual(invoke(),0)
            state = json.loads((output/"resumo.json").read_text(encoding="utf-8"))
            self.assertEqual(state["status"],"concluido")
            self.assertEqual(state["faixas_analisadas"],8)
            self.assertEqual(state["contagens"]["pt_consistente"],4)
            self.assertEqual(state["contagens"]["pt_br_referencia"],3)
            self.assertEqual(state["contagens"]["outro_idioma"],1)
            self.assertEqual(state["contagens"]["revisar"],1)
            self.assertEqual(state["contagens"]["instrumental"],1)
            self.assertEqual(state["contagens"]["sem_letra"],1)
            self.assertEqual(state["musicas_brasileiras_agrupadas"],2)
            self.assertEqual(invoke(),0)
            with contextlib.closing(sqlite3.connect(output/"base_brasileira.sqlite3")) as conn:
                conn.row_factory = sqlite3.Row
                self.assertEqual(conn.execute("SELECT count(*) FROM portugues").fetchone()[0],4)
                self.assertEqual(conn.execute("SELECT quantidade_versoes FROM base_brasileira WHERE track_id=1").fetchone()[0],2)
                text = conn.execute("SELECT letra FROM portugues WHERE track_id=4").fetchone()[0]
                self.assertNotIn("[00:",text)
                self.assertEqual(conn.execute("SELECT origem_status FROM portugues WHERE track_id=8").fetchone()[0],"nao_resolvido")
                conn.execute("UPDATE portugues SET letra=?,texto_sha256='diferente' WHERE track_id=3",(EN,))
                conn.commit()
                app.group_music(conn)
                self.assertEqual(conn.execute("SELECT count(*) FROM base_brasileira").fetchone()[0],1)
                self.assertEqual(conn.execute("SELECT count(*) FROM musicas WHERE conflito_letra=1").fetchone()[0],1)
            self.assertEqual(original,(source.stat().st_size,source.stat().st_mtime_ns))


if __name__ == "__main__":
    unittest.main()
