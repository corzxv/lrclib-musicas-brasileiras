# Cruzar o CSV Kaggle com as letras brasileiras

O script `cruzar_spotify_lrclib.py` funciona localmente, sem API e sem pacotes
adicionais. Usa o CSV `spotify_data.csv` e a seleção brasileira já concluída.
Os arquivos de origem são abertos somente para leitura.

## Critérios

1. Artista e título com caixa e espaços padronizados.
2. Na ausência dessa chave, uma segunda tentativa remove acentos e pontuação.
   Aceita o nome original ou canônico do artista na referência brasileira.
3. Confere a duração: milissegundos do CSV contra segundos do LRCLIB, com diferença
   máxima de 5 segundos. Compara todas as versões dos grupos aprovados.
4. Se mais de um grupo for compatível, separa o caso para revisão.

Não remove palavras como `ao vivo`, `remix` e `medley` do título. Não usa busca por
similaridade entre todas as músicas. Essas escolhas reduzem correspondências
indevidas, mas deixam possíveis correspondências de fora.

O recorte contém 137.332 grupos, com 331.849 versões aprovadas. Não consulta as
33 milhões de faixas novamente. Um artista ausente significa ausência nesta
seleção, e não que ele seja estrangeiro ou que não exista no dump completo.
Continuam valendo as limitações da referência brasileira e da identificação por nome.

## Executar no PowerShell

Dentro da pasta do projeto, para uma amostra aleatória reproduzível:

```powershell
.\.venv\Scripts\python.exe .\cruzar_spotify_lrclib.py --amostra 10000
```

Para processar o CSV inteiro:

```powershell
.\.venv\Scripts\python.exe .\cruzar_spotify_lrclib.py
```

Os caminhos padrão já apontam para o CSV informado e para a base brasileira
deste projeto. Para usar outros caminhos:

```powershell
.\.venv\Scripts\python.exe .\cruzar_spotify_lrclib.py --csv 'C:\dados\spotify_data.csv' --banco 'C:\dados\base_brasileira.sqlite3' --saida '.\resultados_cruzamento_novo'
```

Também aceita `--tolerancia-segundos` e `--semente`. A semente padrão da amostra é
`20261117`. A execução não tem retomada: se interromper, repita o comando.

## Consultar os resultados

O CSV inteiro gera a pasta `resultados_cruzamento_spotify`. A amostra usa
`resultados_cruzamento_piloto`.

| Arquivo | Conteúdo |
| --- | --- |
| `correspondencias.csv` | Todas as linhas processadas, metadados originais, status e IDs LRCLIB. Sem letras. |
| `musicas_unicas_por_artista.csv` | Tabela principal: uma linha por grupo de música e artista, com a letra representante e listas de anos, gêneros e IDs. |
| `musicas_unicas_por_artista.jsonl.gz` | A tabela principal comprimida, com uma linha JSON por registro. |
| `letras_unicas_por_artista.csv` | Tabela auxiliar: uma linha por artista de referência e hash do texto. Preserva variações de letra dentro dos grupos. |
| `letras_unicas_por_artista.jsonl.gz` | A tabela auxiliar comprimida, com uma linha JSON por registro. |
| `resumo.json` | Contagens, critérios, caminhos, identificação das origens e tempo de execução. |

Os CSVs usam UTF-8 com BOM e ponto e vírgula como separador. Letras têm quebras de
linha dentro de campos entre aspas. Conte registros com um leitor de CSV, não
com uma contagem de linhas do arquivo. A coluna inicial sem nome vira `indice_csv`.

`status_match` pode ser:

- `encontrada`: artista, título e duração compatíveis em um único grupo.
- `sem_artista_no_recorte`: artista não encontrado nas chaves desta seleção.
- `sem_titulo_no_recorte`: artista encontrado, título não encontrado.
- `revisar_duracao`: título e artista encontrados, mas duração ausente ou incompatível.
- `revisar_multiplos_grupos`: mais de um grupo compatível.

Casos para revisão só recebem `candidato_track_id` quando há uma duração
comparável. Os IDs de correspondência confirmada ficam vazios nesses casos.

## Unicidade e anos

Uma linha na tabela principal significa um grupo de artista e título-base da
extração anterior. Álbuns e versões do mesmo grupo ficam reunidos. Esse critério
não comprova que sejam composições únicas, e a normalização pode deixar títulos
equivalentes em grupos diferentes.

Na tabela auxiliar, uma linha significa um texto normalizado por artista de
referência. É útil para consultar as variações dentro dos grupos. O hash vem
da extração anterior e ignora caixa, pontuação e marcadores da letra. Textos
diferentes permanecem separados; o mesmo texto com artistas diferentes também.

A linha representante prioriza a chave mais estrita, depois a menor diferença
de duração, a maior popularidade e o ID como desempate. Os outros IDs, gêneros,
anos e grupos são preservados nas colunas de listas. O representante não é
escolhido pelo ano mais antigo. Para dividir treino e teste, agrupe por
`letra_sha256` globalmente, evitando que o mesmo texto caia nos dois conjuntos.

`year` e `genre` são preservados como informados no Kaggle. O CSV recebido tem
anos de 2000 a 2023 e não contém álbum, ISRC ou ID do artista. Não é possível
concluir por esse arquivo que `year` seja o ano original da composição ou da
primeira gravação. Isso limita o período e a interpretação do estudo temporal.

A taxa de correspondência sobre o CSV inteiro inclui músicas de outros países.
Ela não mede a cobertura de todas as músicas brasileiras existentes.

## Resultado desta execução

Foram processadas 1.159.764 linhas, com 18.557 correspondências aceitas,
17.239 grupos de música e artista e 1.045 artistas. A tabela auxiliar reúne
17.942 textos por artista. Há 746 casos para revisar a duração e 78 com mais
de um grupo compatível. O [relatório](docs/cruzamento/RELATORIO.md) registra
a execução e as conferências.

Para validar o código:

```powershell
.\.venv\Scripts\python.exe -m unittest test_cruzar_spotify_lrclib -v
```
