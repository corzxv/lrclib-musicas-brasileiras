"""Mede a presença de datas ligadas à escrita de obras no MusicBrainz."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import random
from uuid import UUID

from enriquecer_musicbrainz import APIError, MusicBrainz, ROOT, source_fingerprint, valid_date


def amostra(metadados, por_decada, semente):
    decadas = defaultdict(dict)
    with metadados.open(encoding="utf-8-sig", newline="") as arquivo:
        for linha in csv.DictReader(arquivo, delimiter=";"):
            if linha["status"] != "encontrada_com_data":
                continue
            ano = int(linha["ano_lancamento"])
            if 1970 <= ano <= 2026 and linha["mbid_gravacao"]:
                decadas[ano // 10 * 10].setdefault(linha["mbid_gravacao"], linha)
    rng = random.Random(semente)
    for decada, gravacoes in sorted(decadas.items()):
        for mbid in rng.sample(sorted(gravacoes), min(por_decada, len(gravacoes))):
            yield decada, gravacoes[mbid]


def ler_obras(dados):
    obras = {}
    for relacao in (dados or {}).get("relations", []):
        obra = relacao.get("work")
        if relacao.get("type") != "performance" or not obra:
            continue
        creditos = []
        for credito in obra.get("relations", []):
            if credito.get("type") not in ("lyricist", "writer", "composer") or not credito.get("artist"):
                continue
            inicio, fim = credito.get("begin"), credito.get("end")
            creditos.append({
                "tipo": credito["type"], "nome": credito["artist"]["name"],
                "inicio": inicio if valid_date(inicio) else None,
                "fim": fim if valid_date(fim) else None,
            })
        obras[obra["id"]] = {"id": obra["id"], "titulo": obra["title"], "creditos": creditos}
    return list(obras.values())


def executar(metadados, saida, por_decada, semente):
    selecionadas = list(amostra(metadados, por_decada, semente))
    if not selecionadas:
        raise ValueError("Nenhuma gravação elegível no piloto MusicBrainz.")
    saida.mkdir(parents=True, exist_ok=True)
    api = MusicBrainz(saida / "cache")
    resultados = []
    for decada, linha in selecionadas:
        mbid = str(UUID(linha["mbid_gravacao"]))
        resultado = {
            "musica_id_lrclib": linha["musica_id"], "artista": linha["artista"],
            "titulo_lrclib": linha["titulo"], "mbid_gravacao": mbid,
            "primeiro_lancamento_conhecido": linha["data_lancamento"],
            "decada_lancamento_amostrada": decada, "metodo_match": linha["metodo_correspondencia"],
            "fonte_gravacao": f"https://musicbrainz.org/recording/{mbid}",
        }
        try:
            dados = api.get(f"recording/{mbid}", {"inc": "work-rels+work-level-rels+artist-rels"})
        except APIError as exc:
            resultado.update(status="falha_consulta", erro=str(exc), obras=[])
        else:
            obras = ler_obras(dados)
            algum_credito_datado = any(c["inicio"] or c["fim"] for o in obras for c in o["creditos"])
            algum_letrista_datado = any(
                c["tipo"] == "lyricist" and (c["inicio"] or c["fim"])
                for o in obras for c in o["creditos"]
            )
            if not dados:
                status = "gravacao_indisponivel"
            elif not obras:
                status = "sem_obra_vinculada"
            elif algum_letrista_datado:
                status = "revisar_credito_letrista_datado"
            elif algum_credito_datado:
                status = "revisar_outro_credito_datado"
            else:
                status = "obra_sem_credito_escrita_datado"
            resultado.update(status=status, obras=obras)
        resultados.append(resultado)
        print(f"{len(resultados)}/{len(selecionadas)} {resultado['status']}", flush=True)
    resumo = {
        "metadados": source_fingerprint(metadados), "semente": semente, "por_decada": por_decada,
        "gravacoes": len(resultados), "artistas": len({r["artista"] for r in resultados}),
        "solicitacoes": api.calls, "cache": api.hits,
        "por_status": Counter(r["status"] for r in resultados),
        "por_decada_lancamento": Counter(r["decada_lancamento_amostrada"] for r in resultados),
        "escopo": "Amostra de gravações do piloto anterior, estratificada pelo lançamento conhecido.",
        "regra": "Datas em créditos são evidências para revisão. Nenhum ano de composição é atribuído automaticamente.",
    }
    for nome, valor in (("evidencias_musicbrainz.json", resultados), ("resumo_musicbrainz.json", resumo)):
        temporario = saida / (nome + ".tmp")
        temporario.write_text(json.dumps(valor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporario.replace(saida / nome)
    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadados", type=Path, default=ROOT / "resultados_musicbrainz/metadados_musicbrainz.csv")
    parser.add_argument("--saida", type=Path, default=ROOT / "resultados_datas_historicas")
    parser.add_argument("--por-decada", type=int, default=3)
    parser.add_argument("--semente", type=int, default=19702026)
    args = parser.parse_args()
    if args.por_decada < 1:
        parser.error("Use ao menos uma gravação por década.")
    executar(args.metadados, args.saida, args.por_decada, args.semente)
