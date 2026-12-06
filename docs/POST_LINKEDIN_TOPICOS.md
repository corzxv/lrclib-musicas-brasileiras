# O que uma rede neural encontra nas letras brasileiras?

Futebol, saudade de quem pegou a estrada, amor, oração. Para um trabalho da disciplina de Redes Neurais, agrupamos os textos de **36.179 registros de músicas brasileiras com ano disponível**. Acompanhamos os grupos nos **34.528 registros de 1970 a 2026**.

Usamos um Transformer para representar as letras e o BERTopic para agrupá-las. Depois, lemos exemplos de cada grupo. Encontramos futebol e torcida, estrada e saudade, fé e louvor, afetos e memória, paz e relacionamentos, e um grupo bem amplo com vocabulário afetivo. O sétimo agrupamento trouxe uma pista sobre o método. Dos 80 registros do Mastruz com Leite naquele grupo, 79 mencionavam “Mastruz” no texto.

O grupo com vocabulário afetivo passou de **47,74% nos anos 1970 para 64,00% em 2020–2026**. Ele inclui letras sobre amor, convivência e música. A cobertura também muda ao longo do tempo. Nos anos 1970, há **3.138 registros de 36 artistas**. Nos anos 2010, são **9.121 de 701 artistas**. Por isso, a leitura das curvas precisa levar em conta o conteúdo das letras e quem está presente na coleção.

O painel e o GIF mostram os sete grupos e as **12.372 letras que ficaram fora dos grupos** no recorte. Nesse conjunto, marcado como ruído pelo algoritmo, estão *Aquarela do Brasil*, na voz de Ney Matogrosso, e *Você Só Pensa Em Grana*, de Zeca Baleiro.

Letras do LRCLIB. Anos de catálogo do Kaggle e de lançamento de gravações no MusicBrainz. Trabalho da disciplina de Redes Neurais inspirado na dissertação JuriDiscovery, de Loreane Brandizzi.
