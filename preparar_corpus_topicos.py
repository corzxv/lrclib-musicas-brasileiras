"""Prepara o corpus e a amostra de descoberta para a análise temática."""

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from auditar_base import LABELS
from preparar_treino import AUDITORIA, BASE, ROOT, carregar_auditoria, carregar_base


AMOSTRAS_POR_PERIODO = 450
LIMITE_POR_ARTISTA = 10
SEMENTE = 20261126
SAIDA = ROOT / "resultados_topicos" / "descoberta" / "corpus_topicos.jsonl.gz"


def selecionar_corpus(registros):
    por_texto = defaultdict(list)
    for registro in registros:
        por_texto[registro["texto_limpo_sha256"]].append(registro)

    corpus = []
    for versoes in por_texto.values():
        if len({r["periodo"] for r in versoes}) == 1:
            # Prefere a versão sem sinalização da auditoria e desempata pelo ID.
            corpus.append(min(versoes, key=lambda r: (bool(r["motivos_revisao"]), r["musica_id_lrclib"])))
    return sorted(corpus, key=lambda r: r["musica_id_lrclib"])


def selecionar_amostra(corpus):
    por_periodo = defaultdict(list)
    for registro in corpus:
        if not registro["motivos_revisao"]:
            por_periodo[registro["periodo"]].append(registro)

    rng = Random(SEMENTE)
    ids = set()
    for periodo in LABELS:
        candidatos = por_periodo[periodo]
        rng.shuffle(candidatos)
        por_artista = Counter()
        selecionadas = 0
        for registro in candidatos:
            artista = registro["artista_ref"]
            if por_artista[artista] >= LIMITE_POR_ARTISTA:
                continue
            ids.add(registro["musica_id_lrclib"])
            por_artista[artista] += 1
            selecionadas += 1
            if selecionadas == AMOSTRAS_POR_PERIODO:
                break
        if selecionadas < AMOSTRAS_POR_PERIODO:
            raise ValueError(
                f"{periodo}: {selecionadas} letras disponíveis "
                f"para {AMOSTRAS_POR_PERIODO} vagas com o limite por artista."
            )
    return ids


def salvar_corpus(corpus, ids, saida):
    campos = (
        "musica_id_lrclib", "texto_limpo_sha256", "artista_ref", "genero_kaggle",
        "ano_kaggle", "periodo", "motivos_revisao", "letra",
    )
    saida.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=saida.parent) as pasta:
        temporario = Path(pasta) / saida.name
        with gzip.open(temporario, "wt", encoding="utf-8", newline="\n") as arquivo:
            for registro in corpus:
                linha = {campo: registro[campo] for campo in campos}
                linha["descoberta"] = registro["musica_id_lrclib"] in ids
                arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")
        temporario.replace(saida)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--auditoria", type=Path, default=AUDITORIA)
    parser.add_argument("--saida", type=Path, default=SAIDA)
    args = parser.parse_args()

    registros = carregar_base(args.base, carregar_auditoria(args.auditoria))
    corpus = selecionar_corpus(registros)
    ids = selecionar_amostra(corpus)
    salvar_corpus(corpus, ids, args.saida)
    principal = sum(not r["motivos_revisao"] for r in corpus)
    print(
        f"{len(corpus):,} letras exportadas | {principal:,} no corpus principal | "
        f"{len(ids):,} na amostra de descoberta"
    )
    print(args.saida)


if __name__ == "__main__":
    main()
