# Resultados do BERTopic nas letras com ano

## Cobertura do agrupamento

O BERTopic foi ajustado diretamente aos **30.472 textos distintos** dos **36.179 registros com ano disponível**, com mínimo de 50 textos por grupo e `min_samples=5`. Cada texto distinto entrou uma vez no ajuste. Depois, o resultado foi associado a seus registros na base. Foram encontrados sete grupos, com 23.144 registros agrupados (63,97%) e 13.035 marcados como ruído (36,03%). [Método e arquivos do Colab](COLAB_EVOLUCAO_TOPICOS.md)

Nos mesmos 36.179 registros, a aplicação dos tópicos aprendidos nas 500 letras do piloto havia agrupado 4.173 registros e deixado 32.006 como ruído (88,47%). A diferença de ruído entre as configurações foi de 52,44 pontos percentuais. A comparação descreve as duas execuções, com ajustes diferentes. [Gráfico de síntese](../resultados_topicos/colab/bertopic_datadas/leitura_resultado_datadas.png)

## Leitura dos grupos

A leitura exploratória examinou 61 letras. Foram três representativas e cinco sorteadas por grupo, além de cinco sorteadas entre as letras classificadas como ruído. Os rótulos são provisórios e as proporções usam os 36.179 registros como denominador.

| Grupo | Registros | Leitura dos exemplos |
| --- | ---: | --- |
| 0 · Grupo amplo com vocabulário afetivo | 20.466 (56,57%) | As letras representativas tratam de amor. A amostra sorteada também inclui letras sobre música, convivência e outros assuntos. É um grupo pouco específico para medir um único tema. |
| 1 · Fé cristã e louvor | 2.160 (5,97%) | Oração, louvor e referências à Bíblia aparecem nos exemplos representativos e sorteados. Exemplos incluem *Momento da Oração* e *Quarto Secreto*. |
| 2 · Afetos e memória | 190 (0,53%) | Há saudade, perda e imagens poéticas. Os três textos representativos são versões de *Meu Primeiro Amor*. |
| 3 · Marca do intérprete Mastruz com Leite | 80 (0,22%) | Todos os registros são do mesmo intérprete, e 79 letras contêm a palavra “Mastruz”. O agrupamento mostra o efeito de assinaturas e falas no texto. |
| 4 · Paz e amor (misto) | 97 (0,27%) | As três letras representativas são versões de *A Paz*. As sorteadas incluem letras sobre relacionamentos e separação. |
| 5 · Estrada e saudade | 68 (0,19%) | Caminhoneiros, boiadeiros, deslocamentos e saudade aparecem em exemplos de artistas diferentes. |
| 6 · Futebol e torcida | 83 (0,23%) | Há letras sobre times e jogos. Também há medleys que repetem o repertório de Jorge Ben Jor, intérprete de 32 registros do grupo. |
| -1 · Ruído | 13.035 (36,03%) | Entre os exemplos há letras sobre amor, dinheiro e identidade brasileira. O código indica que esses textos ficaram fora dos grupos encontrados pelo modelo. |

## Comparação ao longo do tempo

No **Kaggle auditado**, a proporção de letras no grupo 1, fé e louvor, passou de **8,13%** em 2000–2004 para **6,99%** em 2020–2023. Entre os **mesmos 62 artistas**, com pelo menos três letras em cada ponta e peso igual para cada artista, a proporção média passou de **8,19%** para **8,93%**. A direção da diferença mudou com a composição da amostra e a ponderação. Esse resultado ajuda a mostrar por que uma curva agregada deve ser examinada antes de virar uma afirmação sobre a evolução das letras.

Nas séries por período, Kaggle trabalha com ano de catálogo e MusicBrainz com lançamento da gravação. O gráfico de ruído mostra a fração de letras que ficou fora dos agrupamentos em cada faixa. Cobertura por fonte, número de artistas e versões da mesma composição influenciam os resultados. [Série de tópicos](../resultados_topicos/colab/bertopic_datadas/topicos_no_tempo.png) · [Série de ruído](../resultados_topicos/colab/bertopic_datadas/ruido_no_tempo.png)

## Discussão para o trabalho

A descoberta direta na base datada produziu grupos com níveis diferentes de interpretação. O grupo de fé e louvor oferece um exemplo de assunto recorrente e legível. Os agrupamentos de medleys, versões e marcas de intérprete mostram que o modelo também reconhece semelhanças de repertório e transcrição. Para a apresentação, vale usar esses casos em conjunto e mostrar o ruído como parte do resultado. A comparação por artista oferece um exemplo concreto da cautela necessária ao interpretar as curvas.
