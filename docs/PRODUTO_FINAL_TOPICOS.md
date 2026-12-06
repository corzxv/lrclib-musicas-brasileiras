# Como ler o estudo das letras brasileiras

Este guia documenta a rodada anterior. O [relatório metodológico revisado](../output/pdf/Relatorio_metodologico_letras_1970_2026.pdf) reúne os novos testes e a leitura atual dos tópicos.

O **painel e o GIF** usam o mesmo recorte, de **1970 a 2026**, com **34.528 registros**. A data mais antiga disponível é de 1941. O corte em 1970 preserva **95,4% da base datada** e aumenta a cobertura de artistas em relação às décadas anteriores. A coleção inteira tem **137.332 registros**.

[Gráfico da cobertura](../resultados_topicos/panorama_geral/cobertura_da_base.png) · [Painel dos tópicos](../resultados_topicos/panorama_geral/panorama_dos_topicos.png) · [GIF por década](../resultados_topicos/panorama_geral/evolucao_todos_os_grupos.gif) · [Mapa dos vetores](../resultados_topicos/panorama_geral/mapa_neural_todos_os_grupos.png) · [Texto para LinkedIn](POST_LINKEDIN_TOPICOS.md)

## Qual é o tamanho real da base?

Cada registro agrupa versões pelo **artista e título-base**, tal como na extração do LRCLIB. Uma mesma obra pode aparecer em registros de artistas diferentes. Para o BERTopic, textos limpos idênticos entram uma vez no ajuste. Depois, cada registro recebe a atribuição do seu texto. Por isso, as duas colunas abaixo respondem a perguntas diferentes.

| Recorte | Registros | Textos limpos distintos | Artistas |
| --- | ---: | ---: | ---: |
| Coleção local do LRCLIB | 137.332 | 114.505 | 4.788 |
| Sem ano de catálogo ou lançamento aproveitado | 101.153 | 88.136 | 4.735 |
| Com ano, de 1941 a 2026 | 36.179 | 30.472 | 1.064 |
| Registros de 1941 a 1969 | 1.651 | 1.149 | 20 |
| **Recorte principal, de 1970 a 2026** | **34.528** | **29.376** | **1.064** |

Os totais de textos e artistas podem se sobrepor entre recortes. Há **4.103 textos idênticos em registros com e sem ano**. A coleção completa tem **84.033 textos distintos a mais** do que os usados no ajuste datado. É material disponível para estudar temas e testar se os agrupamentos se sustentam em mais artistas. Para situar esses registros no tempo, seria preciso obter um ano defensável. [Cobertura por recorte e por década](../resultados_topicos/panorama_geral/cobertura_por_periodo.csv)

## Por que começar em 1970?

A década de 1940 tem 39 registros, todos de Luiz Gonzaga. Os anos 1950 têm 100 registros de quatro artistas. O recorte ganha volume e variedade a partir de 1970, embora o início continue concentrado. Roberto Carlos, por exemplo, representa **297 dos 3.138 registros dos anos 1970**. Cada ponto do painel usa como denominador todos os registros daquela faixa, incluindo o ruído.

| Faixa | Registros | Textos distintos na faixa | Artistas | Registros com MusicBrainz como fonte principal | Ruído |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1970–1979 | 3.138 | 2.226 | 36 | 3.138 | 1.441 (45,9%) |
| 1980–1989 | 3.604 | 2.678 | 45 | 3.604 | 1.422 (39,5%) |
| 1990–1999 | 4.736 | 3.583 | 56 | 4.736 | 1.846 (39,0%) |
| 2000–2009 | 9.343 | 8.224 | 508 | 5.069 | 3.254 (34,8%) |
| 2010–2019 | 9.121 | 8.641 | 701 | 3.472 | 3.059 (33,5%) |
| 2020–2026 | 4.586 | 4.473 | 558 | 1.340 | 1.350 (29,4%) |
| **1970–2026** | **34.528** | **29.376** | **1.064** | **21.359** | **12.372 (35,8%)** |

O ano prioritário vem do **MusicBrainz** quando há data do lançamento da gravação vinculada. Nos demais casos, aproveitamos o ano de catálogo do **Kaggle**. No recorte principal, 21.359 registros usam o primeiro e 13.169 usam o segundo. A data de gravação ou de catálogo pode ser posterior à composição da letra.

O outro número, **15.955**, conta todos os registros com ano Kaggle aprovado na auditoria, inclusive os que têm também um ano MusicBrainz. Esse número aparecia no painel de 2000 a 2023 da versão anterior. O painel atual usa a base consolidada, como o GIF. A troca na cobertura por fonte é visível na tabela: as três primeiras faixas usam MusicBrainz, e as faixas posteriores misturam catálogos. A última faixa cobre sete anos e tem 57 registros em 2026. As curvas descrevem a coleção disponível. [Cruzamento LRCLIB e Kaggle](../CRUZAR_BASES.md) · [Séries detalhadas, incluindo a janela anterior a 1970](../resultados_topicos/panorama_geral/topicos_por_periodo.csv)

## O que a rede neural faz com cada letra?

1. O **Multilingual E5 Small**, um Transformer pré-treinado, transforma cada letra em um vetor de 384 números que representa o texto. A descoberta usa a letra como entrada. A fonte do ano entra na etapa dos gráficos.
2. O **UMAP** reduz as dimensões dos vetores. O **HDBSCAN** procura vizinhanças densas e devolve o número do grupo ou o código `-1`. Neste ajuste, usamos no mínimo 50 textos por grupo e `min_samples=5`.
3. O **c-TF-IDF** destaca termos de cada grupo. A leitura de 61 exemplos ajuda a escolher os nomes e a reconhecer grupos dominados por versões ou assinaturas.

O modelo já executado ajustou os grupos nos **30.472 textos distintos de toda a base datada**. Para o painel e o GIF, selecionamos as atribuições entre 1970 e 2026. O mapa mostra uma projeção de 272 textos da base datada, amostrados por grupo. Cada ponto é um texto e as cruzes cinza indicam o ruído. [Relatório da execução](RESULTADOS_BASE_DATADA.md) · [Notebook da base datada](../Topicos_Base_Datada_Colab.ipynb) · [Documentação do BERTopic](https://maartengr.github.io/BERTopic/getting_started/outlier_reduction/outlier_reduction.html)

## O que ficou no ruído?

No recorte principal, **22.156 registros entraram em um dos sete grupos** e **12.372 receberam `-1`**. Esses 12.372 têm letra, ano e vetor. O rótulo registra que o HDBSCAN deixou o texto fora dos agrupamentos densos encontrados nesse ajuste. Letras semelhantes a vários grupos, assuntos pouco frequentes e padrões de transcrição são hipóteses para investigar. A atribuição sozinha dá pouca informação sobre a causa em cada letra. [Sobre o rótulo `-1` no BERTopic](https://maartengr.github.io/BERTopic/getting_started/outlier_reduction/outlier_reduction.html)

Dos cinco textos sorteados para ler o ruído, estes registros mostram a variedade que já existe lá. Os anos são os usados na base.

| Exemplo no ruído | Ano | O que aparece na letra |
| --- | ---: | --- |
| *Aquarela do Brasil*, Ney Matogrosso | 1987 | Samba, imagens do Brasil e identidade nacional |
| *Você Só Pensa Em Grana*, Zeca Baleiro | 2000 | Relação amorosa com humor sobre dinheiro e consumo |
| *Tática Infalível – Ao Vivo*, Luan Santana | 2019 | Fim de relacionamento, ciúme e encenação nas redes sociais |
| *Cachorro Combina Com Cadela*, Priscila Senna | 2015 | Traição e descoberta de uma relação paralela |

O ruído fica visível nas curvas. Dá para usar esses registros para procurar assuntos que o primeiro ajuste separou pouco, começando por uma amostra por década e intérprete. A proporção de ruído mede a cobertura do agrupamento nessa configuração.

## Por que apareceu o Mastruz com Leite?

O grupo tem **80 registros, todos da banda**, e **79 mencionam “Mastruz”** no texto. Outros **181 registros da mesma banda** mencionam a palavra e ficaram no grupo amplo. A assinatura ajuda a explicar a proximidade, junto com outros elementos das letras e do repertório.

Em um diagnóstico separado, retiramos a expressão com o nome da banda em 77 textos distintos. Com os centros de comparação fixos, a quantidade de vetores mais próximos do centro do grupo passou de **74 para 61**. Isso mostra que a marca afeta a representação. O grupo aparece no painel como **marca de intérprete**. Para medir o quanto essa limpeza altera os tópicos de fato, o teste correspondente é um novo ajuste com as assinaturas retiradas e as mesmas opções de agrupamento.

## Como ler as curvas dos sete grupos

| Grupo | Registros no recorte | 1970–1979 → 2020–2026 | Leitura dos exemplos |
| --- | ---: | ---: | --- |
| 0 · Vocabulário afetivo | 19.527 | 47,74% → 64,00% | Grupo amplo. Aparecem amor, música, convivência e outros assuntos. |
| 1 · Fé e louvor | 2.135 | 4,46% → 5,93% | Oração e louvor aparecem em diversos intérpretes, como Voz da Verdade e Aline Barros. |
| 2 · Afetos e memória | 177 | 0,96% → 0,07% | Saudade e perda. As letras mais representativas são versões de *Meu Primeiro Amor*. |
| 3 · Mastruz com Leite | 80 | 0,00% → 0,24% | Marca do intérprete. O pico está nos anos 1990. |
| 4 · Paz e amor | 97 | 0,29% → 0,20% | Grupo misto. Inclui versões de *A Paz* e letras sobre relacionamentos. |
| 5 · Estrada e saudade | 64 | 0,16% → 0,11% | Caminhoneiros, boiadeiros e deslocamento. |
| 6 · Futebol e torcida | 76 | 0,48% → 0,02% | Jogos e times, com versões e medleys. Jorge Ben Jor reúne 29 registros nesse recorte. |
| −1 · Ruído | 12.372 | 45,92% → 29,44% | Os registros sem grupo permanecem no denominador. |

O grupo amplo é o que mais ganha participação entre as pontas. A variedade interna e a mudança de intérpretes e fontes limitam a leitura dessa curva como tendência de letras de amor. Como diagnóstico complementar, a série Kaggle auditada mostra que o resultado muda de direção quando damos peso igual aos mesmos 62 artistas entre 2000–2004 e 2020–2023. [Comparação por artista no Kaggle](../resultados_topicos/panorama_geral/topicos_mesmos_artistas.csv)

Paralelos externos ajudam a contextualizar exemplos. As Copas ajudam a explicar as referências a títulos nas letras de futebol. Os dados da ANTT ajudam a situar o trabalho retratado nas letras de caminhoneiros. O Censo situa a presença evangélica no Distrito Federal, enquanto o tópico de fé e louvor é medido no catálogo brasileiro. Cada fonte descreve seu próprio universo. [História das finais do Brasil, FIFA](https://www.fifa.com/pt/articles/historia-brasil-finais-copa-mundo-fifa) · [Relatório de 2024, ANTT](https://www.gov.br/antt/pt-br/acesso-a-informacao/transparencia-e-prestacao-de-contas/prestacao-de-contas-anuais/2024/relatorio-anual-circunstanciado-2024_28_04.pdf#page=103) · [Censo 2022, IBGE](https://agenciadenoticias.ibge.gov.br/media/com_mediaibge/arquivos/3f1708b5d315aca50d5a7d8764469c45.pdf#page=9)
