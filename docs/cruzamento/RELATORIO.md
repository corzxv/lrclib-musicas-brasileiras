# Cruzamento do CSV Kaggle com o recorte brasileiro LRCLIB

Execução local em 17/11/2026, com artista, título e duração. Sem chamadas de API.

## Entradas

- `spotify_data.csv`: 1.159.764 registros, com IDs de faixa distintos.
- `base_brasileira.sqlite3`: seleção de letras em português e artistas da referência brasileira.
- 137.332 grupos aprovados, com 331.849 versões disponíveis para comparar.

O dump de 33.714.178 faixas já tinha sido processado na extração anterior.
Este cruzamento usa apenas a seleção aprovada, sem percorrer o dump novamente.
Os dois arquivos de entrada permaneceram inalterados.

## Resultado

| Status | Registros |
| --- | ---: |
| Correspondência aceita | 18.557 |
| Artista não encontrado neste recorte | 1.118.224 |
| Artista encontrado, título não encontrado | 22.159 |
| Revisar duração | 746 |
| Revisar mais de um grupo compatível | 78 |
| Total | 1.159.764 |

Das correspondências aceitas, 15.219 usaram caixa e espaços padronizados.
Outras 3.338 precisaram da normalização de acentos e pontuação. Todas passaram
pela conferência de duração, com diferença máxima de 5 segundos e mediana de
0,253 segundo.

A tabela principal contém **17.239 grupos de música e artista**, de
**1.045 artistas**. Reúne álbuns e versões conforme os grupos da extração
anterior. Cada grupo recebe uma letra representante e as listas de IDs Spotify,
anos e gêneros das faixas associadas.

A tabela auxiliar contém **17.942 textos por artista**, com **17.913 hashes
globais distintos**. Essa contagem difere da principal porque algumas versões
têm pequenas diferenças de letra e alguns grupos compartilham o mesmo texto.
Nenhuma dessas contagens comprova o número de composições únicas.

## Piloto e validação

Uma amostra aleatória de 10.000 linhas, com semente `20261117`, encontrou
158 correspondências. Na execução final, o piloto levou cerca de 16 segundos
e o CSV inteiro, incluindo as duas tabelas agrupadas, cerca de 42 segundos.
O tempo varia conforme o cache de leitura. As medidas estão nos resumos.

As conferências compararam todas as colunas originais, na ordem de entrada,
com o CSV de correspondências. As durações dos matches foram recalculadas.
As letras exportadas foram conferidas no SQLite, e as listas de anos, gêneros
e IDs foram reconciliadas com as faixas correspondentes.

CSV e JSONL comprimido foram conferidos nas duas unidades de agrupamento.
A tabela principal tem um registro por grupo e reúne cada faixa aceita uma
única vez. Os testes automatizados incluem normalização, unidades de duração,
ambiguidade, versões de letra, agrupamento e preservação das origens.

## Limitações

- A ausência nesta seleção não prova que a música falte no dump inteiro ou que
  o artista seja estrangeiro. A referência de artistas brasileiros é incompleta.
- Não usamos correspondência aproximada de nomes. Grafias muito diferentes e
  participações podem ficar sem match.
- Os anos do CSV vão de 2000 a 2023. São preservados como `year`, sem assumir
  que sejam o ano da composição ou da primeira gravação. Relançamentos podem
  ter anos recentes para músicas antigas.
- Os gêneros são rótulos do Kaggle, preservados sem validação externa. Não
  comprovam o gênero musical de cada letra.
- Os grupos de artista e título-base podem manter duplicatas residuais. Para
  treino e teste, `letra_sha256` ajuda a reunir textos idênticos globalmente,
  inclusive os interpretados por artistas diferentes.

As letras e os CSVs completos ficam em `resultados_cruzamento_spotify`, fora do
Git. O repositório guarda o script, testes, instruções e os resumos pequenos.

Consulte [CRUZAR_BASES.md](../../CRUZAR_BASES.md) para executar e abrir os resultados.
