import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parents[1]
RESULTADOS = ROOT / "resultados_topicos" / "revisao_metodologica"
DESTINO = ROOT / "output" / "pdf" / "Relatorio_metodologico_letras_1970_2026.pdf"
PAPEL = colors.HexColor("#F9F9F6")
TINTA = colors.HexColor("#152736")
MUTED = colors.HexColor("#46596A")
AZUL = colors.HexColor("#224C97")
VERDE = colors.HexColor("#126B68")
LINHA = colors.HexColor("#CED9DE")
PAINEL = colors.HexColor("#ECF2F5")

for nome, arq in [("Calibri", "calibri.ttf"), ("CalibriBold", "calibrib.ttf"), ("CalibriItalic", "calibrii.ttf")]:
    pdfmetrics.registerFont(TTFont(nome, str(Path("C:/Windows/Fonts") / arq)))
pdfmetrics.registerFontFamily("Calibri", normal="Calibri", bold="CalibriBold", italic="CalibriItalic")


def estilo(nome, fonte="Calibri", tamanho=12, entrelinha=16, cor=TINTA, depois=8):
    return ParagraphStyle(nome, fontName=fonte, fontSize=tamanho, leading=entrelinha,
                          textColor=cor, spaceAfter=depois, alignment=TA_LEFT,
                          allowWidows=False, allowOrphans=False)


ESTILOS = {
    "hero": estilo("hero", "CalibriBold", 36, 37, depois=12),
    "titulo": estilo("titulo", "CalibriBold", 27, 30, depois=13),
    "h2": estilo("h2", "CalibriBold", 17, 20, depois=7),
    "lead": estilo("lead", tamanho=14, entrelinha=18, depois=11),
    "corpo": estilo("corpo"),
    "tabela": estilo("tabela", tamanho=10.6, entrelinha=13, depois=0),
    "coluna": estilo("coluna", "CalibriBold", 10.5, 12.5, colors.white, 0),
    "numero": estilo("numero", "CalibriBold", 25, 28, AZUL, 0),
    "rotulo": estilo("rotulo", tamanho=10.8, entrelinha=13, cor=MUTED, depois=0),
    "nota": estilo("nota", tamanho=10.6, entrelinha=14, cor=MUTED, depois=7),
}


def p(texto, tipo="corpo"):
    return Paragraph(texto, ESTILOS[tipo])


def tabela(cabecalhos, linhas, larguras):
    dados = [[p(c, "coluna") for c in cabecalhos], *[[p(str(c), "tabela") for c in linha] for linha in linhas]]
    t = Table(dados, colWidths=larguras, hAlign="LEFT", repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TINTA),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPEL]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, -1), (-1, -1), .6, LINHA),
    ]))
    return t


def numeros(pares):
    dados = [[p(numero, "numero"), p(rotulo, "rotulo")] for numero, rotulo in pares]
    t = Table([[coluna for coluna in dados]], colWidths=[168] * len(dados), hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PAINEL), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 13),
        ("LEFTPADDING", (0, 0), (-1, -1), 13), ("LINEAFTER", (0, 0), (-2, -1), .75, colors.white),
    ]))
    return t


def arquivo_link(url, texto):
    return f'<link href="{url}" color="#224C97"><u>{texto}</u></link>'


def pagina(canvas, doc):
    largura, altura = A4
    canvas.setTitle("Revisão metodológica das letras brasileiras de 1970 a 2026")
    canvas.setFont("CalibriBold", 9)
    canvas.setFillColor(AZUL)
    canvas.drawString(44, altura - 34, "REDES NEURAIS  /  LETRAS BRASILEIRAS")
    canvas.setStrokeColor(LINHA)
    canvas.line(44, altura - 42, largura - 44, altura - 42)
    canvas.line(44, 39, largura - 44, 39)
    canvas.setFillColor(MUTED)
    canvas.setFont("Calibri", 9)
    canvas.drawString(44, 25, "Revisão metodológica  •  LRCLIB, MusicBrainz e Kaggle")
    canvas.drawRightString(largura - 44, 25, str(doc.page))


def esquema_ruido():
    d = Drawing(504, 169)
    d.add(Rect(0, 0, 504, 169, strokeColor=None, fillColor=PAINEL))
    grupos = [
        (92, 104, AZUL, [(0, 0), (-16, 8), (17, 10), (3, 17), (12, -9), (-11, -14), (1, -7), (21, -17)]),
        (392, 91, VERDE, [(0, 0), (12, 12), (-15, 9), (-6, 15), (17, -6), (-5, -13), (-19, -2), (2, -7)]),
    ]
    for x, y, cor, pontos in grupos:
        d.add(Circle(x, y, 36, strokeColor=cor, strokeWidth=1.2, fillColor=None))
        for dx, dy in pontos:
            d.add(Circle(x + dx, y + dy, 3.2, fillColor=cor, strokeColor=None))
    for x, y in [(179, 72), (203, 117), (282, 130), (285, 52), (329, 105), (224, 76)]:
        d.add(Circle(x, y, 3.6, fillColor=MUTED, strokeColor=None))
    d.add(String(92, 43, "Grupo A", fontName="CalibriBold", fontSize=12, textAnchor="middle", fillColor=TINTA))
    d.add(String(392, 36, "Grupo B", fontName="CalibriBold", fontSize=12, textAnchor="middle", fillColor=TINTA))
    d.add(String(244, 28, "Pontos fora dos grupos · código −1", fontName="CalibriBold", fontSize=11,
                 textAnchor="middle", fillColor=MUTED))
    return d


def abertura():
    return [
        p("Como encontramos tópicos<br/>nas letras brasileiras", "hero"),
        p("Revisão da base, do agrupamento e do ruído de 1970 a 2026", "lead"),
        numeros([("34.528", "registros no recorte"), ("29.376", "letras distintas após limpeza"),
                 ("1.064", "artistas no recorte")]), Spacer(1, 18),
        p("Qual é a nossa base?", "h2"),
        p("As letras vieram do <b>LRCLIB</b>. O projeto selecionou letras em português de artistas presentes em uma referência brasileira e agrupou versões pelo artista e pelo título-base. Um registro representa esse par. Uma letra idêntica pode aparecer em mais de um registro, por exemplo em gravações de intérpretes diferentes."),
        tabela(["Etapa", "Registros", "Textos distintos"], [
            ("Coleção local", "137.332", "114.505"),
            ("Com ano disponível, de 1941 a 2026", "36.179", "30.472"),
            ("<b>Recorte principal, de 1970 a 2026</b>", "<b>34.528</b>", "<b>29.376</b>"),
            ("Com letra e sem ano aproveitável", "101.153", "88.136"),
        ], [300, 97, 107]), Spacer(1, 16),
        p("De onde saem os anos?", "h2"),
        p("No recorte principal, <b>21.359</b> registros usam a data de lançamento da gravação vinculada no MusicBrainz e <b>13.169</b> usam o ano de catálogo do Kaggle. A data pode ser posterior à composição. O corte em 1970 preserva 95,4% dos registros datados. A fonte de data e a variedade de artistas mudam ao longo da série."),
        p("O motivo do corte aparece no volume. Nos anos 1940, temos 39 registros de um artista. Nos anos 1970, temos 3.138 de 36 artistas. Nos anos 2010, temos 9.121 de 701 artistas."),
        p("Os 101.153 registros sem ano oferecem material para novas descobertas temáticas. O recorte temporal é a parte da base em que podemos vincular cada registro a uma faixa de ano.", "nota"),
        PageBreak(),
    ]


def metodologia():
    return [
        p("Como a letra vira grupo", "titulo"),
        p("A descoberta começa pelo texto. Os anos entram depois, quando contamos quantos registros de cada grupo aparecem em cada período.", "lead"),
        p("<b>1. A rede representa cada letra.</b> O Transformer Multilingual E5 Small lê o texto e devolve 384 números, chamados de vetor ou <i>embedding</i>. Letras parecidas tendem a ficar mais próximas nesse espaço. Palavras de uma assinatura de palco também podem aproximar textos."),
        p("<b>2. O HDBSCAN decide quais vizinhanças viram grupos.</b> Primeiro o UMAP resume os vetores em cinco coordenadas. O HDBSCAN conecta pontos próximos, examina essas conexões em diferentes escalas e mantém as regiões densas que persistem. O tamanho mínimo define quantos textos um grupo precisa ter. O parâmetro <i>min_samples</i> influencia o quanto a vizinhança precisa ser densa."),
        p("<b>3. Lemos os grupos para entender o assunto.</b> O BERTopic destaca termos que aparecem mais naquele grupo do que no conjunto dos grupos, usando c-TF-IDF. A leitura de letras centrais e sorteadas mostra se as palavras apontam para um assunto comum, uma versão da mesma obra ou uma assinatura de intérprete."),
        Spacer(1, 5), esquema_ruido(), Spacer(1, 6),
        p("Esquema do agrupamento. Cada ponto representa uma letra. As duas regiões ilustram grupos estáveis. Pontos cinza recebem o código −1. A decisão real usa cinco coordenadas.", "nota"),
        p("Por que uma letra acaba como ruído?", "h2"),
        p("Se o texto fica numa região dispersa, entre grupos ou numa vizinhança pequena demais para a configuração, o HDBSCAN pode deixá-lo fora dos grupos selecionados. O código <b>−1</b> registra essa decisão. A letra continua na base e no denominador das curvas. Ela pode ter um assunto claro para quem lê."),
        p("Na rodada anterior, por exemplo, <i>Aquarela do Brasil</i> na voz de Ney Matogrosso e <i>Você Só Pensa Em Grana</i> de Zeca Baleiro ficaram no ruído. Esses exemplos têm temas legíveis e mostram a variedade que pode ficar fora.", "nota"),
        PageBreak(),
    ]


def comparacao_loreane():
    return [
        p("Onde o estudo segue Loreane", "titulo"),
        p("O JuriDiscovery é a referência para descobrir, nomear e avaliar agrupamentos. Aproveitamos essa estrutura para analisar letras.", "lead"),
        tabela(["Etapa", "JuriDiscovery", "Neste estudo"], [
            ("Preparar textos", "Resumiu ementas e extraiu a descrição do caso e as questões em discussão.",
             "Compara a preparação existente com a retirada de assinaturas de transcrição. Também testa trechos centrais da letra."),
            ("Representar e agrupar", "BERTimbau → UMAP → HDBSCAN.",
             "Multilingual E5 Small → UMAP → HDBSCAN. Testa os parâmetros de UMAP descritos na dissertação."),
            ("Interpretar os grupos", "Palavras-chave, exemplos próximos do centro, rotulação e fusão assistidas por LLM.",
             "Palavras-chave e leitura de exemplos centrais e sorteados. Cada rótulo é uma interpretação que precisa se sustentar nas letras."),
            ("Comparar e avaliar", "Estudo de ablação com número de tópicos, ruído e coerência NPMI.",
             "Compara ruído, NPMI, tamanho e concentração por artista. A leitura qualitativa diferencia assunto de repertório e transcrição."),
        ], [96, 198, 210]), Spacer(1, 16),
        p("Quanto ruído havia na dissertação?", "h2"),
        p("A Tabela 4.2 registra <b>3.779 documentos em ruído de 11.775</b> no resultado final, ou <b>32,1%</b>. A seção de limitações usa a aproximação de 31%. O NPMI foi de 0,32 para 0,43 na última etapa, com a mesma quantidade de ruído. Isso mostra que a interpretação e a consolidação de tópicos podem melhorar com o mesmo número de textos agrupados."),
        p("O que aconteceu nas nossas rodadas anteriores?", "h2"),
        p("O modelo ajustado em 500 letras deixou <b>82,45%</b> sem grupo quando aplicado à coleção inteira. Aqueles primeiros exemplos lidos, como os 45 do piloto, serviam para interpretar, e a descoberta era feita pelos agrupamentos. Quando o BERTopic foi ajustado diretamente à base datada, o ruído no recorte de 1970 a 2026 era de <b>35,83%</b>. São execuções com universos e formas de ajuste diferentes."),
        p("Fonte principal. Brandizzi, Loreane Evelyn Nazareth. <i>JuriDiscovery</i>, UnB, 2026. Seções 3.1.4 a 3.1.9, Tabela 4.2 e seção 5.2. Consultar também "
          + arquivo_link("https://hdbscan.readthedocs.io/en/latest/parameter_selection.html", "parâmetros do HDBSCAN") + " e "
          + arquivo_link("https://maartengr.github.io/BERTopic/getting_started/outlier_reduction/outlier_reduction.html", "documentação do BERTopic sobre ruído") + ".", "nota"),
        PageBreak(),
    ]


def fmt(valor, casas=0):
    return f"{valor:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def pct(valor):
    return fmt(valor, 2) + "%"


def ler_csv(caminho):
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def pagina_testes(dados, revisao):
    rotulos = {
        "trechos_originais": "Trechos antes da limpeza",
        "limpeza_mesmas_opcoes": "Limpeza com as mesmas opções",
        "umap_loreane": "Limpeza e UMAP de Loreane",
        "vizinhanca_menos_exigente": "Vizinhança menos exigente",
        "grupos_menores": "Tamanho mínimo menor",
        "ramos_mais_especificos": "Grupos mais específicos",
    }
    antiga = dados["coerencia"]["referencia_colab"]["npmi_medio"]
    linhas = [("<b>Texto integral, referência do Colab</b>", "7", "35,83%", fmt(antiga, 3), "56,55%")]
    for nome, r in dados["configuracoes"].items():
        prefixo, sulfixo = ("<b>", "</b>") if nome == revisao["configuracao"] else ("", "")
        npmi = dados["coerencia"][nome]["npmi_medio"]
        linha = [rotulos[nome], str(r["topicos"]), pct(r["ruido_pct"]), fmt(npmi, 3), pct(r["maior_grupo_pct"])]
        linhas.append([prefixo + x + sulfixo for x in linha])
    return [
        p("O que os testes mudaram", "titulo"),
        p("Refizemos o agrupamento sobre os textos de 1970 a 2026 e comparamos mudanças de preparação e de configuração. Os mesmos registros entram na contagem de cada rodada."),
        p(f"A limpeza alterou <b>{fmt(dados['preparo_alterou_registros'])} registros</b>. Ela retirou rubricas, linhas com o nome do artista e a assinatura textual identificada no caso Mastruz com Leite. Os seis ensaios usam até cinco versos de partes diferentes da letra, extraídos do texto original. Isso reduziu a mediana de 207 para 28 palavras."),
        tabela(["Configuração", "Grupos", "Ruído", "NPMI", "Maior grupo"], linhas, [218, 58, 77, 64, 87]),
        Spacer(1, 10),
        p(f"O NPMI mede se os termos de um grupo aparecem próximos com mais frequência do que o esperado pelo acaso. Usamos {fmt(dados['textos_referencia_npmi'])} letras e janelas de 20 palavras para todos os resultados da tabela. A leitura dos exemplos sustenta a interpretação temática.", "nota"),
        p(revisao["decisao_modelo"]),
        p(revisao["validacao_trechos"], "nota"),
        p("O que fazer com o Mastruz com Leite", "h2"),
        p(revisao["mastruz"]),
        PageBreak(),
    ]


def paginas_catalogo(revisao, linhas):
    tabela_por_id = {int(r["topico"]): r for r in linhas}
    linhas_relatorio = []
    for t in revisao["topicos"]:
        n = int(tabela_por_id[t["id"]]["registros"])
        linhas_relatorio.append((
            f"<b>{t['id']} · {escape(t['rotulo'])}</b>", fmt(n),
            escape(t["exemplos"]), escape(t["leitura"]),
        ))
    assert set(tabela_por_id) == {t["id"] for t in revisao["topicos"]} | {-1, -2}
    return [
        p("O que apareceu nos grupos", "titulo"),
        p(revisao["intro_topicos"], "lead"),
        tabela(["Grupo", "Registros", "Exemplos", "Interpretação"], linhas_relatorio, [115, 62, 158, 169]),
        Spacer(1, 13),
        p("O que foi possível recuperar do ruído?", "h2"),
        p(revisao["leitura_ruido"]),
        p("Foi uma revisão assistida de textos, mantendo a atribuição original registrada. A validação em artistas separados mediu concordância com os grupos já existentes. Cada proposta para o ruído passou por leitura, sem uma segunda avaliação independente.", "nota"),
        PageBreak(),
    ]


def pagina_evolucao(revisao):
    return [
        p("Como os grupos aparecem no tempo", "titulo"),
        p("Cada ponto usa todos os registros da faixa como denominador, incluindo o ruído. A revisão preserva os identificadores dos grupos da rodada integral.", "lead"),
        Image(str(Path(__file__).with_name("relatorio") / "revisao_curvas.png"), width=504, height=revisao["altura_grafico"]),
        Spacer(1, 10),
        p(revisao["leitura_tempo"]),
        p("Os períodos diferem em volume, artistas e fonte da data. As três primeiras décadas usam MusicBrainz como fonte prioritária. As seguintes misturam MusicBrainz e Kaggle. A faixa final, de 2020 a 2026, é mais curta. As curvas mostram a composição da coleção estudada.", "nota"),
        p(revisao["teste_sensibilidade"], "nota"),
    ]


def diagnostico_visual(revisao):
    return [
        PageBreak(),
        p("Onde o ruído ficou no mapa", "titulo"),
        p("O mapa usa 900 letras distintas da rodada exploratória com trechos limpos e o UMAP da dissertação. As duas coordenadas desenhadas são parte das cinco usadas pelo HDBSCAN.", "lead"),
        Image(str(Path(__file__).with_name("relatorio") / "revisao_mapa.png"), width=504, height=337), Spacer(1, 11),
        p("Pontos podem parecer próximos no desenho e ainda se separar nas outras coordenadas. O mapa ajuda a localizar concentrações e regiões de transição. A interpretação temática vem da leitura das letras.", "nota"),
        p(revisao["conclusao"]),
    ]


def topicos_exploratorios(revisao):
    pasta = RESULTADOS / revisao["config_exploratoria"]
    por_id = {int(r["topico"]): r for r in ler_csv(pasta / "topicos.csv")}
    taxas = {(r["inicio"], int(r["topico"])): float(r["percentual"]) for r in ler_csv(pasta / "por_decada.csv")}
    assert set(por_id) == {t["id"] for t in revisao["topicos_exploratorios"]} | {-1}
    linhas = [
        (f"<b>{t['id']} · {escape(t['rotulo'])}</b>", fmt(int(por_id[t["id"]]["registros"])),
         f"{pct(taxas['1970', t['id']])} → {pct(taxas['2020', t['id']])}", escape(t["leitura"]))
        for t in revisao["topicos_exploratorios"]
    ]
    return [
        PageBreak(),
        p("Outros assuntos que apareceram", "titulo"),
        p("O ensaio com os parâmetros de UMAP da dissertação revelou dez grupos. Como 78,91% ficaram fora, estas são pistas para aprofundar a descoberta. As duas pontas das séries usam todos os registros das respectivas faixas.", "lead"),
        tabela(["Grupo experimental", "Registros", "1970–79 → 2020–26", "Leitura dos exemplos"], linhas, [135, 60, 116, 193]),
        Spacer(1, 12),
        p("A busca por grupos mais específicos recuperou padrões de samba, viola, sertão e festa. A seleção dos versos também aumentou a influência de refrões e vocalizações em alguns grupos. Os rótulos ajudam a ler esse ensaio e continuam sujeitos a revisão.", "nota"),
    ]


def main():
    dados = json.loads((RESULTADOS / "comparacao.json").read_text(encoding="utf-8"))
    revisao = json.loads((Path(__file__).with_name("relatorio") / "revisao_topicos_leitura.json").read_text(encoding="utf-8"))
    grupos = ler_csv(RESULTADOS / revisao["configuracao"] / "topicos.csv")
    elementos = (abertura() + metodologia() + comparacao_loreane() + pagina_testes(dados, revisao)
                 + paginas_catalogo(revisao, grupos) + pagina_evolucao(revisao)
                 + topicos_exploratorios(revisao) + diagnostico_visual(revisao))
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(DESTINO), pagesize=A4, leftMargin=44, rightMargin=44, topMargin=64, bottomMargin=51)
    doc.build(elementos, onFirstPage=pagina, onLaterPages=pagina)
    print(DESTINO)


if __name__ == "__main__":
    main()
