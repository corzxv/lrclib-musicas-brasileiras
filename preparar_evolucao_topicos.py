"""Combina a base LRCLIB local e os metadados já auditados para o Colab."""

import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from preparar_corpus_topicos import ROOT, SAIDA as CORPUS_AUDITADO
from preparar_treino import limpar_letra


PASTA = ROOT / "resultados_topicos" / "colab"
CORPUS = PASTA / "corpus_evolucao.jsonl.gz"
BASE_COMPLETA = ROOT / "resultados_base_metadados" / "base_brasileira_letras.jsonl.gz"


def preparar(base=BASE_COMPLETA, auditado=CORPUS_AUDITADO, saida=CORPUS):
    with gzip.open(auditado, "rt", encoding="utf-8") as arquivo:
        revisados = {r["musica_id_lrclib"]: r for l in arquivo if not (r := json.loads(l))["motivos_revisao"]}
    vistos = set()
    saida.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=saida.parent) as pasta:
        temporario = Path(pasta) / saida.name
        with (
            gzip.open(base, "rt", encoding="utf-8") as entrada,
            gzip.open(temporario, "wt", encoding="utf-8", compresslevel=4, newline="\n") as destino,
        ):
            for linha in entrada:
                registro = json.loads(linha)
                identificador = registro["musica_id"]
                if identificador in vistos:
                    raise ValueError(f"ID repetido na base consolidada: {identificador}")
                vistos.add(identificador)
                revisado = revisados.pop(identificador, None)
                dados = {
                    "musica_id": identificador,
                    "artista": registro["artista_ref"],
                    "ano": registro["ano"],
                    "fonte_ano": registro["fonte_ano"],
                    "ano_kaggle_auditado": revisado["ano_kaggle"] if revisado else None,
                    "ano_musicbrainz": registro["ano_lancamento_musicbrainz"],
                    "descoberta": bool(revisado and revisado["descoberta"]),
                    "letra": revisado["letra"] if revisado else limpar_letra(registro["letra"] or ""),
                }
                destino.write(json.dumps(dados, ensure_ascii=False, separators=(",", ":")) + "\n")
        if revisados:
            raise ValueError(f"{len(revisados)} IDs da auditoria estão ausentes da base consolidada.")
        temporario.replace(saida)
    return saida


if __name__ == "__main__":
    print(preparar())
