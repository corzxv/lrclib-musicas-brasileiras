"""Verificacoes pequenas de selecao, copia da versao atual e retomada."""
import contextlib
import gzip
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import extrair_por_titulo as app


class FakeModel:
    def predict(self, titles, k=1):
        values = {
            "um dia bonito": ("pt", 0.9),
            "a luz da manhã": ("pt", 0.8),
            "outro dia": ("pt", 0.7),
            "quase certo": ("pt", 0.4),
        }
        found = [values.get(title, ("en", 0.99)) for title in titles]
        return [["__label__" + lang] for lang, _ in found], [[score] for _, score in found]


class PipelineTest(unittest.TestCase):
    def test_selection_resume_and_exports(self):
        temporary = app.ROOT / ".tmp"
        temporary.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temporary) as name:
            root = Path(name)
            source = root / "origem.sqlite3"
            folder = root / "resultado"
            model = root / "modelo.bin"
            model.write_bytes(b"modelo simulado")
            with contextlib.closing(sqlite3.connect(source)) as conn, conn:
                conn.executescript("""
                    CREATE TABLE tracks (id INTEGER PRIMARY KEY, name TEXT, artist_name TEXT,
                                         album_name TEXT, duration REAL, last_lyrics_id INTEGER);
                    CREATE TABLE lyrics (id INTEGER PRIMARY KEY, plain_lyrics TEXT,
                                         synced_lyrics TEXT, instrumental INTEGER);
                """)
                conn.executemany("INSERT INTO tracks VALUES (?, ?, 'Artista', 'Album', 180, ?)", [
                    (1, "Um Dia Bonito", 11), (3, "English title", 12),
                    (8, " A LUZ DA MANHÃ\n", 13), (9, "Um Dia Bonito", 14),
                    (10, "Outro Dia", None), (11, None, 12), (12, "Quase Certo", 12),
                ])
                conn.executemany("INSERT INTO lyrics VALUES (?, ?, ?, ?)", [
                    (1, "revisao antiga que nao deve ser copiada", None, 0),
                    (11, "English lyrics are intentionally kept here", None, 0),
                    (12, "Esta letra portuguesa nao deve influenciar a selecao", None, 0),
                    (13, None, "[00:01.00] Somente sincronizada", 0),
                    (14, None, None, 1),
                ])
            before = (source.stat().st_size, source.stat().st_mtime_ns)
            common = ["--banco", str(source), "--saida", str(folder), "--modelo", str(model), "--lote", "2"]
            fake_fasttext = types.SimpleNamespace(load_model=lambda _: FakeModel())

            def invoke(*args):
                with patch.dict(sys.modules, {"fasttext": fake_fasttext}), \
                     patch.object(sys, "argv", ["extrair_por_titulo.py", *common, *args]), \
                     contextlib.redirect_stdout(io.StringIO()):
                    return app.main()

            self.assertEqual(invoke("--limite", "2"), 0)
            summary = json.loads((folder / "resumo.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "pausado")
            self.assertEqual(summary["faixas_analisadas"], 2)
            self.assertEqual(invoke(), 0)
            summary = json.loads((folder / "resumo.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "concluido")
            self.assertEqual(summary["faixas_analisadas"], 7)
            self.assertEqual(summary["titulos_selecionados"], 4)
            self.assertEqual(summary["letras_extraidas"], 2)
            self.assertEqual(summary["titulos_distintos_selecionados"], 3)
            self.assertEqual(invoke(), 0)  # Executar de novo nao duplica.
            with contextlib.closing(sqlite3.connect(folder / "resultados.sqlite3")) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM candidatas").fetchone()[0], 4)
                text = conn.execute("SELECT letra FROM candidatas WHERE track_id=1").fetchone()[0]
                self.assertIn("English", text)  # Prova que so o titulo decide.
                self.assertEqual(conn.execute("SELECT count(*) FROM candidatas WHERE track_id=3").fetchone()[0], 0)
            self.assertEqual(invoke("--resumo"), 0)
            self.assertEqual(invoke("--consultar", "Artista"), 0)
            self.assertEqual(invoke("--exportar"), 0)
            with gzip.open(folder / "letras_candidatas.jsonl.gz", "rt", encoding="utf-8") as stream:
                self.assertEqual(len([json.loads(line) for line in stream]), 2)
            self.assertEqual(before, (source.stat().st_size, source.stat().st_mtime_ns))
            with self.assertRaisesRegex(ValueError, "mudou"):
                invoke("--min-score", "0.3")

    def test_title_normalization_and_cache_eviction(self):
        detector = app.TitleDetector(FakeModel(), cache_size=1)
        self.assertEqual(app.title_key("  A LUZ DA MANHA\u0303\n "), "a luz da manhã")
        first, count = detector.predict(["um dia bonito", "um dia bonito", ""])
        self.assertEqual(count, 1)
        self.assertEqual(first[0], ("pt", 0.9))
        _, count = detector.predict(["um dia bonito", "outro dia", "um dia bonito"])
        self.assertEqual(count, 1)
        self.assertEqual(len(detector.cache), 1)


if __name__ == "__main__":
    unittest.main()
