import csv
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "resultados_topicos/exploracao_visual"


def pct(valor):
    return f"{valor:.2f}%".replace(".", ",")


def numero(valor):
    return f"{valor:,}".replace(",", ".")


def main():
    data = json.loads((RESULT / "dados_visuais.json").read_text(encoding="utf-8"))
    l = [
        "# O que dizem as letras brasileiras, de 1970 a 2026", "",
        "Os gráficos acompanham 34.528 registros. Um registro corresponde ao par artista e título-base. O ano vem do lançamento associado no MusicBrainz ou do catálogo do Kaggle. A faixa final termina em 2026 e tem sete anos.", "",
        "- `danca_e_paisagens.gif` acompanha as duas curvas por faixa.",
        "- `mapas_dos_topicos.gif` percorre os 6 grupos da análise integral, os 10 do ensaio e o ruído de cada rodada. As imagens individuais estão em `mapas/`.",
        "- `mudancas_no_ensaio.png` mostra altas e quedas em pontos percentuais.",
        "- `triagem_de_assuntos.png` mostra os sinais lexicais e o resultado da leitura de uma amostra.",
        "- `catalogo_topicos.csv` traz os valores de todas as faixas, inclusive os numeradores e denominadores, por recorte e grupo.", "",
        "O mapa destaca letras distintas em uma projeção 2D dos vetores E5. A amostragem dá visibilidade aos grupos pequenos. A densidade visual do mapa depende da amostragem. O grupo e a linha do tempo vêm das atribuições já calculadas no recorte inteiro.", "",
        "## Dança, festa e imagens da natureza", "",
        "Entre 1970–1979 e 2020–2026, Dança e festa vai de 31/3.138 para 179/4.586 registros, e Água e paisagens passa de 125/3.138 para 42/4.586. No MusicBrainz, que sozinho tem 1.340 registros na faixa final, as duas direções se repetem. Dança e festa termina em 2,54% e Água e paisagens em 1,72%. Contar textos idênticos uma vez por década também preserva as duas direções. A mudança do perfil de artistas e de datas segue importante.", "",
        "A música *Vai Ter Piseiro* exemplifica o tipo de letra que aparece na ponta recente. *Parabéns*, de Tim Maia, mostra o mesmo agrupamento em outra época. *Memória das Águas*, de Maria Bethânia, ilustra imagens de paisagem. Em *O Bêbado e a Equilibrista*, de Elis Regina, imagens do céu e da natureza aparecem dentro de uma narrativa de outro assunto. Os exemplos ajudam a interpretar o que o agrupamento reuniu.", "",
        "## O que o nome amplo quer dizer", "",
        "*Sozinho*, de Caetano Veloso, e *Construção*, de Chico Buarque, aparecem no mesmo grupo da rodada integral. A primeira gravação ilustra o repertório afetivo. A segunda trata da vida e da morte de um trabalhador. Uma curva desse grupo descreve a atribuição do modelo. Uma curva sobre amor exigiria um grupo ou uma avaliação mais específica.", "",
        "Em Paz e relações, *A Paz* do Roupa Nova é uma versão de *Heal the World*. A gravação de *A Paz* de Gilberto Gil é outra composição e aparece no ruído. *Faltando um Pedaço*, de Djavan, está no mesmo grupo do Roupa Nova e é uma canção sobre amor. Esse contraste explica por que o grupo recebeu um rótulo misto.", "",
        "## O que a busca encontrou sobre criminalidade, violência e sexo", "",
        "A busca percorreu todas as letras integrais e contou registros com expressões pré-selecionadas. Uma letra pode ser sinalizada em mais de uma categoria. A leitura exploratória de 60 sinalizados nas duas pontas distingue ocorrências contextualizadas de metáforas e ambiguidades. Como a revisão olha somente os sinalizados, a cobertura de menções que escapam à busca permanece desconhecida.", "",
        "- **Conteúdo sexual.** Os marcadores passaram de 18/3.138 (0,57%) para 135/4.586 (2,94%). Com MusicBrainz na ponta final, são 20/1.340 (1,49%). A leitura confirmou referência sexual em 5 de 15 textos sinalizados dos anos 1970 e em 15 de 15 no período final. ‘Orgia’ às vezes indicava festa e ‘transar’ podia significar lidar com alguém ou com algo. A curva mede esse vocabulário e suas mudanças de sentido e cobertura.",
        "- **Criminalidade.** Os sinais passaram de 3/3.138 (0,10%) para 19/4.586 (0,41%). Entre 15 sinalizados lidos na última faixa, só 5 faziam uma referência contextual que atendia ao critério. Expressões como ‘assalto aos sentidos’ indicam a ambiguidade. Em um recorte tão pequeno e variável, a evolução temática permanece inconclusiva.",
        "- **Violência.** Os sinais foram 5/3.138 (0,16%) e 7/4.586 (0,15%). A revisão achou muito uso figurado nos sinalizados dos anos 1970 e referências mais diretas na ponta final. *Mulheres de Atenas* descreve coerção e agressão e passa fora da lista de expressões. A curva de marcadores deixa violência relevante sem medir.", "",
        "## Fontes para situar as canções", "",
        "- [Construção no catálogo oficial de Chico Buarque](https://www.chicobuarque.com.br/obra/album/12)",
        "- [Sozinho, de Peninha, na gravação de Caetano Veloso, no repertório do Ecad](https://www4.ecad.org.br/noticias/ecad-presenteia-participantes-da-promocao-cd-de-ouro/)",
        "- [Faltando um Pedaço na discografia de Djavan](https://djavan.com.br/en/discography/seduzir/)",
        "- [A Paz, versão de Heal the World, na gravação com Roupa Nova](https://www.youtube.com/watch?v=Ft3VDIoEa80)",
        "- [Mulheres de Atenas no catálogo oficial de Chico Buarque](https://www.chicobuarque.com.br/obra/cancao/155)",
        "- [Samba de Roda do Estado da Bahia no Iphan](https://bcr.iphan.gov.br/bens-culturais/samba-de-roda-do-reconcavo-baiano/). A trajetória de patrimônio cultural contextualiza o samba como prática. O agrupamento textual mede o repertório presente na nossa coleção.", "",
    ]
    rows = []
    for modo, config in data.items():
        l += [f"## {config['nome']}", ""]
        if modo == "exploratorio":
            l += ["Os 10 grupos vêm do ensaio com até cinco versos. Esse ensaio tem 78,91% de ruído e serve para levantar hipóteses de temas.", ""]
        else:
            l += ["Os seis grupos principais somam 22.117 registros. A revisão de transcrição reúne mais 80 e o ruído, 12.331.", ""]
        l += ["| Grupo | Registros | 1970–79 | 2020–26 | Exemplos |", "| --- | ---: | ---: | ---: | --- |"]
        for t, g in config["quadros"].items():
            n = sum(r[2] for r in g["serie"])
            inicial, final = g["serie"][0][1], g["serie"][-1][1]
            l.append(f"| {g['nome']} | {numero(n)} | {pct(inicial)} | {pct(final)} | {g['exemplos'].replace(' | ', ' e ')} |")
            for fonte, serie in [("Consolidada", g["serie"]), *g["bases"].items()]:
                for ano, taxa, q, total in serie:
                    rows.append([config["nome"], t, g["nome"], fonte, ano, min(ano+9,2026), q, total, f"{taxa:.6f}", g["descricao"], g["exemplos"]])
        l.append("")
    (RESULT / "LEIA-ME.md").write_text("\n".join(l), encoding="utf-8")
    with (RESULT / "catalogo_topicos.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["modelo", "codigo", "tema", "recorte", "inicio", "fim", "registros_no_grupo", "registros_na_faixa", "percentual", "leitura", "exemplos"])
        w.writerows(rows)
    arquivos = ["LEIA-ME.md", "catalogo_topicos.csv", "danca_e_paisagens.gif", "mapas_dos_topicos.gif", "danca_e_paisagens.png",
                "mudancas_no_ensaio.png", "triagem_de_assuntos.png", "triagem_por_decada.csv", "leitura_triagem.csv", "regras_triagem.json"]
    mapas = sorted((RESULT/"mapas").glob("*.png"))
    assert len(mapas) == 18 and len(rows) == 324
    with ZipFile(RESULT / "material_visual_letras_1970_2026.zip", "w", ZIP_DEFLATED) as z:
        for p in [*(RESULT/a for a in arquivos), *mapas]:
            z.write(p, p.relative_to(RESULT))
    with ZipFile(RESULT / "material_visual_letras_1970_2026.zip") as z:
        assert z.testzip() is None


if __name__ == "__main__":
    main()
