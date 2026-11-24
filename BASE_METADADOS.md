# Base brasileira com ano e gênero

O CSV reúne os 137.332 grupos de música e artista do LRCLIB. O JSONL comprimido
leva as mesmas colunas e a letra completa de cada grupo. Os IDs ligam ambas as
exportações ao banco brasileiro. Campos ainda sem evidência ficam vazios no
CSV ou nulos no JSONL. A lista de gêneros fica vazia quando não há rótulos.

| Arquivo em `resultados_base_metadados` | Conteúdo |
| --- | --- |
| `base_brasileira_metadados.csv` | Título, artista, ano, década, lista de gêneros e dados de origem. |
| `base_brasileira_letras.jsonl.gz` | Uma linha JSON por grupo, com metadados e letra. |
| `cobertura_por_decada.csv` | Grupos com ano e com ano e gênero, por década e fonte de data. |
| `cobertura_por_decada_genero.csv` | Grupos por década, gênero e nível de origem do rótulo. Um grupo pode aparecer em mais de um gênero. |
| `resumo.json` | Contagens de preenchimento, fontes e estágio da busca. |

O cruzamento existente procura título e artista correspondentes. A duração é
usada para conferir a gravação quando o método exige. A consolidação usa os IDs
de grupo resultantes desses cruzamentos e evita multiplicar linhas.

## Cobertura desta execução

Há 19.605 grupos com ano, 20.090 com gênero e 19.604 com os dois. O lote de
MusicBrainz chegou a 10 artistas, com 2.687 datas de lançamento de gravação.
Na década de 1970 há 584 grupos datados com gênero, de cinco artistas. Para
1970 especificamente, são 41 grupos de dois artistas. A cobertura mais antiga
está concentrada em poucos catálogos. Consulte o [resumo](docs/base_metadados/resumo.json)
para a contagem por fonte e os estados da busca.

## Como ler o ano e o gênero

`ano` prioriza o primeiro lançamento conhecido de uma gravação compatível no
MusicBrainz. Nas demais linhas, usa o ano da faixa representante do Kaggle
quando disponível. `fonte_ano` identifica o critério. As colunas da fonte
mantêm os valores originais. Em particular, o Kaggle pode registrar um
relançamento. Os candidatos documentais de ano de composição ficam em
`ano_composicao_candidato`, com URL e estado da revisão do vínculo com a letra.

`generos` prioriza os rótulos da gravação MusicBrainz, depois os da faixa Kaggle
e depois os do artista MusicBrainz. `fonte_genero` identifica o nível do rótulo.
As listas originais também ficam disponíveis. Uma linha com ano e gênero
preenchidos pode combinar duas fontes. Para análise por década, o CSV permite
filtrar ano MusicBrainz ou gêneros no nível da gravação e da faixa.

## Atualizar

Para gerar a tabela e o pacote de letras com os cruzamentos já salvos:

```powershell
.\.venv\Scripts\python.exe .\consolidar_base_metadados.py
```

Para consultar mais artistas e refazer a tabela:

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py --limite-artistas 100
.\.venv\Scripts\python.exe .\consolidar_base_metadados.py
```

Para percorrer todos os artistas pendentes, omita `--limite-artistas 100`.
A busca agrupa faixas por artista, usa cache e retoma de onde parou. Rode uma
coleta por vez. O MusicBrainz limita o ritmo médio a uma chamada por segundo.
Como os catálogos têm várias páginas, percorrer todos pode levar horas.
As letras e os dados de entrada ficam locais. A busca externa consulta
metadados públicos de artistas e gravações.

A busca de todos os artistas pode deixar lacunas, conforme a disponibilidade do
catálogo e a qualidade do vínculo. O resumo permite medir o ganho de cada lote.
