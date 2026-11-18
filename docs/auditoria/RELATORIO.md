# Auditoria de anos e distribuição

Base de 17.239 grupos de música e artista, com 1.045 artistas e anos informados de 2000 a 2023.
Os arquivos de entrada foram preservados. A auditoria não treinou modelos nem alterou as datas.

## Resultado para o primeiro experimento

Os cinco períodos têm entre 2.712 e 3.979 grupos.
Há volume para um piloto de classificação por período informado no Kaggle.
O ano funciona como referência de catálogo nesta versão. Ele não comprova a época em que a letra foi criada.
As verificações de preenchimento e consistência interna passaram para ano, artista, título e gênero.
O preenchimento não valida a exatidão histórica das datas ou dos rótulos de gênero.

## Distribuição por período

| Período | Grupos | Participação | Artistas | Média por ano |
| --- | --- | --- | --- | --- |
| 2000-2004 | 3.421 | 19,8% | 355 | 684,2 |
| 2005-2009 | 2.712 | 15,7% | 344 | 542,4 |
| 2010-2014 | 3.315 | 19,2% | 410 | 663,0 |
| 2015-2019 | 3.979 | 23,1% | 517 | 795,8 |
| 2020-2023 | 3.812 | 22,1% | 542 | 953,0 |

O último período cobre quatro anos; os outros cobrem cinco. A média anual considera essa diferença.
As contagens usam o ano da linha representante, escolhido no cruzamento por qualidade do match,
duração e popularidade. O representante não foi escolhido pelo ano mais antigo.

## Conferência dos anos

- 985 grupos têm mais de um ano observado nas versões do Kaggle.
- 701 grupos atravessam os períodos de cinco anos.
- Em 400 grupos, o ano representante difere do menor ano observado.
- Usar o menor ano observado mudaria a classe de 276 grupos.
- 71 hashes de texto normalizado aparecem em períodos diferentes,
  envolvendo 145 grupos.

Essas situações sinalizam versões, relançamentos, agrupamentos ou diferenças de cadastro.
Não equivalem a erros confirmados. O menor ano disponível no Kaggle também não comprova a data original.
Os casos estão identificados por ID em `conferencia_anos.csv` e `casos_para_revisao.csv`.

Em 2016 há 279 grupos,
contra 861 em 2015 e
838 em 2017.
Em 2023 há 461 grupos.
São quedas de cobertura desta seleção. Os dados disponíveis não explicam a causa nem permitem
inferir uma queda na produção musical brasileira.

## Comparação parcial com MusicBrainz

Usamos somente os metadados já coletados no piloto anterior, sem novas chamadas de API.
Há 177 grupos comparáveis: 38 com o mesmo ano,
137 com referência MusicBrainz anterior e 2 posterior.
Em 133 casos, a referência MusicBrainz é anterior a 2000.

| Artista | Título Kaggle | Ano Kaggle | Ano MB |
| --- | --- | --- | --- |
| Luiz Gonzaga | No Meu Pé de Serra | 2022 | 1947 |
| Luiz Gonzaga | Penerô Xerém | 2011 | 1941 |
| Luiz Gonzaga | Cortando Pano | 2011 | 1941 |
| Luiz Gonzaga | Asa Branca | 2014 | 1947 |
| Luiz Gonzaga | O Xote das Meninas | 2022 | 1955 |

A comparação usa grupos por artista e título, podendo associar versões diferentes da gravação.
É evidência para revisão, sem substituir automaticamente `year`. O piloto é concentrado em poucos
artistas (Luiz Gonzaga: 147; Anitta: 30).
Suas proporções não podem ser extrapoladas para toda a base.
Cada caso tem método e URL de origem em `comparacao_musicbrainz.csv`.

O MusicBrainz distingue gravações, faixas e lançamentos. A relação entre essas unidades ajuda a
explicar por que uma letra pode estar associada a diferentes datas:
https://musicbrainz.org/doc/Recording

## Gêneros

| Gênero Kaggle | Grupos | Participação |
| --- | --- | --- |
| sertanejo | 6.721 | 39,0% |
| samba | 4.457 | 25,9% |
| forro | 3.027 | 17,6% |
| gospel | 1.162 | 6,7% |
| funk | 988 | 5,7% |
| hard-rock | 150 | 0,9% |
| afrobeat | 139 | 0,8% |
| groove | 120 | 0,7% |
| emo | 96 | 0,6% |
| punk-rock | 59 | 0,3% |

Sertanejo, samba e forró representam 82,4% dos grupos.
Os cinco gêneros mais frequentes somam 94,9%.
Há 50 grupos com mais de um rótulo nas versões associadas.
Os rótulos foram preservados conforme o Kaggle, sem correção automática ou validação externa.
As tabelas usam somente o gênero representante: uma contagem por grupo.

A composição dos gêneros por período está em `genero_por_periodo.csv`. Ela deve acompanhar a
interpretação temporal, pois mudanças no repertório de gêneros também podem mudar o vocabulário.

## Artistas

| Artista | Grupos | Participação |
| --- | --- | --- |
| Bruno & Marrone | 250 | 1,5% |
| Maria Bethânia | 241 | 1,4% |
| Calcinha Preta | 213 | 1,2% |
| Wesley Safadão | 194 | 1,1% |
| Gusttavo Lima | 194 | 1,1% |
| Daniel | 189 | 1,1% |
| Zezé Di Camargo & Luciano | 178 | 1,0% |
| Luiz Gonzaga | 160 | 0,9% |
| Banda Calypso | 147 | 0,9% |
| Jorge Ben Jor | 143 | 0,8% |

Os dez artistas mais frequentes somam 11,1% dos grupos.
Há 82 artistas presentes nos cinco períodos.
As contagens representam os grupos encontrados no cruzamento, sem medir o tamanho completo da discografia.

## Orientação para preparar o treino

1. Manter os 17.239 grupos nesta versão e identificar o alvo como período do ano informado no Kaggle.
2. Preservar anos observados, fonte e flags. Tratar as divergências como casos de análise de sensibilidade,
   sem declarar automaticamente os demais registros historicamente corretos.
3. Manter textos normalizados repetidos e versões relacionadas no mesmo conjunto de treino, validação ou teste.
   A base principal tem 17.121 hashes globais, com 115 hashes em mais de um grupo.
4. Examinar o desempenho por período e gênero e fazer uma avaliação com artistas separados.
5. Interpretar evolução histórica das letras somente com datas cuja relação com a letra tenha sido conferida.
   A extensão para anos anteriores a 2000 fica para uma próxima versão.

Nenhum registro foi excluído por esta auditoria. O script `auditar_base.py` reproduz as tabelas e o relatório.

## Gráficos

![Grupos por período](figuras/grupos_por_periodo.png)

![Cobertura anual](figuras/cobertura_anual.png)

![Gêneros por período](figuras/generos_por_periodo.png)

![Artistas principais](figuras/artistas_principais.png)
