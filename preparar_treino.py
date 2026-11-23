"""Prepara conjuntos para classificar letras pelo período do ano Kaggle."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import html
import json
from pathlib import Path
import random
import re
import tempfile
import unicodedata

from auditar_base import LABELS, fingerprint, period
from diagnosticar_selecao import clean_words


ROOT = Path(__file__).resolve().parent
BASE = ROOT / "resultados_cruzamento_spotify/musicas_unicas_por_artista.jsonl.gz"
AUDITORIA = ROOT / "resultados_auditoria/conferencia_anos.csv"
PARTES = {"treino": 0.8, "validacao": 0.1, "teste": 0.1}
TEMPO = re.compile(r"^(?:\s*\[\d{1,3}:\d{2}(?:[.:]\d+)?\])+|<\d{1,3}:\d{2}(?:[.:]\d+)?>")
MARCADOR = re.compile(
    r"^\s*\[(?:ar|ti|al|by|au|offset|length|re|ve):[^\]]*\]\s*$"
    r"|^\s*\[(?:intro|refr[aã]o|chorus|verse|verso|ponte|bridge|outro|instrumental)(?:\s*\d+)?\]\s*",
    re.IGNORECASE,
)
URL = re.compile(r"https?://\S+", re.IGNORECASE)


def limpar_letra(texto):
    texto = unicodedata.normalize("NFC", html.unescape(texto))
    linhas = []
    for linha in texto.splitlines():
        linha = URL.sub("", MARCADOR.sub("", TEMPO.sub("", linha)))
        linha = " ".join(linha.replace("\ufeff", "").split())
        if linha:
            linhas.append(linha)
    return "\n".join(linhas)


def carregar_auditoria(caminho):
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo, delimiter=";"))
    por_id = {linha["musica_id_lrclib"]: linha for linha in linhas}
    if len(por_id) != len(linhas):
        raise ValueError("A auditoria tem IDs de grupo repetidos.")
    return por_id


def carregar_base(caminho, auditoria):
    registros = {}
    with gzip.open(caminho, "rt", encoding="utf-8") as arquivo:
        for linha in arquivo:
            origem = json.loads(linha)
            musica = origem["musica_id_lrclib"]
            artista = origem["artista_ref"]
            letra_hash = origem["letra_sha256"]
            ano = int(origem["year"])
            faixa = period(ano)
            texto = limpar_letra(origem["letra"])
            palavras = clean_words(texto)
            if not musica or musica in registros or not artista or not letra_hash or not palavras or not faixa or ano != origem["year"]:
                raise ValueError(f"Registro incompleto, inválido ou repetido: {musica}")
            revisao = auditoria.get(musica)
            if (
                revisao is None or revisao["artista_ref"] != artista
                or revisao["letra_sha256"] != letra_hash or int(revisao["ano_representante_kaggle"]) != ano
                or json.loads(revisao["anos_kaggle"]) != origem["anos_kaggle"]
            ):
                raise ValueError(f"A base e a auditoria divergem no grupo {musica}.")
            registros[musica] = {
                "musica_id_lrclib": musica,
                "artista_ref": artista,
                "artista": origem["artista_canonico"],
                "titulo": origem["track_name"],
                "genero_kaggle": origem["genre"],
                "ano_kaggle": ano,
                "periodo": faixa,
                "anos_kaggle": origem["anos_kaggle"],
                "motivos_revisao": json.loads(revisao["motivos_revisao"]),
                "cruza_periodos": bool(int(revisao["cruza_periodos"])),
                "letra_sha256": letra_hash,
                "texto_limpo_sha256": hashlib.sha256(" ".join(palavras).encode("utf-8")).hexdigest(),
                "palavras": len(palavras),
                "letra": texto,
            }
    if not registros or registros.keys() != auditoria.keys():
        raise ValueError("Os IDs da base e da auditoria precisam coincidir.")
    return [registros[chave] for chave in sorted(registros)]


def agrupar(registros):
    # Liga cada artista e textos normalizados idênticos, inclusive entre artistas.
    pais = list(range(len(registros)))

    def raiz(i):
        while pais[i] != i:
            pais[i] = pais[pais[i]]
            i = pais[i]
        return i

    vistos = {}
    for i, registro in enumerate(registros):
        chaves = (
            ("artista", registro["artista_ref"]),
            ("texto", registro["letra_sha256"]),
            ("texto", registro["texto_limpo_sha256"]),
        )
        for chave in chaves:
            anterior = vistos.setdefault(chave, i)
            pais[raiz(i)] = raiz(anterior)
    grupos = defaultdict(list)
    for i, registro in enumerate(registros):
        grupos[raiz(i)].append(registro)
    return list(grupos.values())


def dividir(grupos, semente):
    # Aloca blocos inteiros e busca aproximar as proporções gerais e por período.
    total_periodo = Counter(r["periodo"] for grupo in grupos for r in grupo)
    total = sum(total_periodo.values())
    if any(not total_periodo[faixa] for faixa in LABELS):
        raise ValueError("A base precisa conter exemplos dos cinco períodos.")
    metadados = [(grupo, Counter(r["periodo"] for r in grupo)) for grupo in grupos]
    melhor_erro = float("inf")
    melhor = None
    rng = random.Random(semente)
    for _ in range(24):
        ordem = metadados.copy()
        rng.shuffle(ordem)
        ordem.sort(key=lambda par: len(par[0]), reverse=True)
        por_parte = {nome: [] for nome in PARTES}
        contagens = {nome: Counter() for nome in PARTES}

        def custo(nome, acrescimos, tamanho):
            soma = len(por_parte[nome]) + tamanho
            erro = ((soma/total - PARTES[nome])**2) / PARTES[nome]
            for faixa in LABELS:
                soma_faixa = contagens[nome][faixa] + acrescimos[faixa]
                erro += ((soma_faixa/total_periodo[faixa] - PARTES[nome])**2) / PARTES[nome]
            return erro

        vazio = Counter()
        for grupo, contagem in ordem:
            destino = min(PARTES, key=lambda nome: custo(nome, contagem, len(grupo)) - custo(nome, vazio, 0))
            por_parte[destino].extend(grupo)
            contagens[destino].update(contagem)
        if any(contagens[nome][faixa] == 0 for nome in PARTES for faixa in LABELS):
            continue
        erro = sum(custo(nome, vazio, 0) for nome in PARTES)
        if erro < melhor_erro:
            melhor_erro, melhor = erro, por_parte
    if melhor is None:
        raise ValueError("Não foi possível montar três conjuntos com todos os períodos e grupos separados.")
    return melhor


def verificar(partes, registros):
    donos = {}
    vistos = set()
    for nome, linhas in partes.items():
        for r in linhas:
            musica = r["musica_id_lrclib"]
            if musica in vistos:
                raise ValueError(f"Grupo de música duplicado na divisão: {musica}")
            vistos.add(musica)
            chaves = [("artista", r["artista_ref"]), ("texto", r["letra_sha256"]), ("texto", r["texto_limpo_sha256"])]
            if any(donos.setdefault(chave, nome) != nome for chave in chaves):
                raise ValueError("Há artista ou texto normalizado em mais de um conjunto.")
    if vistos != {r["musica_id_lrclib"] for r in registros}:
        raise ValueError("A divisão não preservou todos os grupos de música.")


def salvar(pasta, partes, resumo):
    nomes = [f"{nome}.jsonl.gz" for nome in PARTES] + ["manifesto.csv", "resumo.json"]
    with tempfile.TemporaryDirectory(dir=pasta, prefix=".preparo-") as temporario:
        destino = Path(temporario)
        primeiro = next(iter(partes["treino"]))
        campos = ["conjunto", *(chave for chave in primeiro if chave != "letra")]
        with (destino / "manifesto.csv").open("w", encoding="utf-8-sig", newline="") as arquivo:
            writer = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
            writer.writeheader()
            for nome, linhas in partes.items():
                # mtime fixo torna os conjuntos comprimidos reproduzíveis.
                with gzip.GzipFile(destino / f"{nome}.jsonl.gz", "wb", mtime=0) as dados:
                    for r in sorted(linhas, key=lambda r: r["musica_id_lrclib"]):
                        exemplo = {k: r[k] for k in ("musica_id_lrclib", "letra", "periodo")}
                        dados.write((json.dumps(exemplo, ensure_ascii=False) + "\n").encode("utf-8"))
                        meta = {k: json.dumps(r[k], ensure_ascii=False) if isinstance(r[k], list) else r[k]
                                for k in campos if k != "conjunto"}
                        writer.writerow({"conjunto": nome, **meta})
        (destino / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for nome in nomes:
            (destino / nome).replace(pasta / nome)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--auditoria", type=Path, default=AUDITORIA)
    parser.add_argument("--saida", type=Path, default=ROOT / "resultados_treino")
    parser.add_argument("--semente", type=int, default=20261123)
    args = parser.parse_args()
    base, auditoria, pasta = args.base.resolve(), args.auditoria.resolve(), args.saida.resolve()
    saidas = ["manifesto.csv", "resumo.json", *(f"{nome}.jsonl.gz" for nome in PARTES)]
    if any((pasta / nome).resolve() in (base, auditoria) for nome in saidas):
        parser.error("A saída coincide com um arquivo de origem.")
    origens = {"base": fingerprint(base), "auditoria": fingerprint(auditoria)}
    registros = carregar_base(base, carregar_auditoria(auditoria))
    grupos = agrupar(registros)
    partes = dividir(grupos, args.semente)
    verificar(partes, registros)
    if origens != {"base": fingerprint(base), "auditoria": fingerprint(auditoria)}:
        raise ValueError("Uma origem mudou durante a preparação.")
    resumo = {
        "status": "concluido", "semente": args.semente, "origens": origens,
        "alvo": "Período do ano da versão representante informado no Kaggle",
        "proporcoes_alvo": PARTES, "registros": len(registros),
        "blocos_artista_texto": len(grupos), "maior_bloco": max(map(len, grupos)),
        "sobreposicao_artista_ou_texto": False,
        "conjuntos": {},
    }
    for nome, linhas in partes.items():
        contagem = Counter(r["periodo"] for r in linhas)
        resumo["conjuntos"][nome] = {
            "registros": len(linhas), "artistas": len({r["artista_ref"] for r in linhas}),
            "percentual_base": round(100*len(linhas)/len(registros), 2),
            "por_periodo": {faixa: contagem[faixa] for faixa in LABELS},
            "por_genero": dict(Counter(r["genero_kaggle"] for r in linhas).most_common()),
            "sinalizados_auditoria": sum(bool(r["motivos_revisao"]) for r in linhas),
            "anos_cruzam_periodos": sum(r["cruza_periodos"] for r in linhas),
        }
    pasta.mkdir(parents=True, exist_ok=True)
    salvar(pasta, partes, resumo)
    print(f"{len(registros)} registros preparados em {pasta}")
    for nome, dados in resumo["conjuntos"].items():
        print(f"{nome}: {dados['registros']} registros, {dados['artistas']} artistas, {dados['percentual_base']}%")


if __name__ == "__main__":
    main()
