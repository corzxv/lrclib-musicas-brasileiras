# Datas e gêneros para o experimento

Usamos a API pública do **MusicBrainz**, sem chave de acesso. Todas as 137.332
músicas são preservadas. Datas ausentes continuam vazias, sem inventar ano.

## Executar

No PowerShell, dentro da pasta do projeto:

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py
```

A coleta continua de onde parou. Os artistas já concluídos são ignorados.
As respostas ficam em cache para evitar consultas repetidas. Pode interromper
com Ctrl+C e repetir o comando. Use somente uma coleta por vez, pois a API
permite no máximo uma chamada por segundo.

Para trabalhar em lotes de 100 novos artistas:

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py --limite-artistas 100
```

Para consultar o andamento, sem fazer chamadas à API:

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py --resumo
```

O tempo depende do tamanho dos catálogos e da resposta da API. É uma coleta
online limitada por requisições, diferente da leitura local do dump.

## O que é salvo

Em `resultados_musicbrainz`:

- `metadados_musicbrainz.csv`: todas as músicas, inclusive pendentes, com
  datas, gêneros, identificadores, fonte e estado da correspondência.
- `metadados.sqlite3`: resultados e mapa de versões, sem alterar o banco original.
- `base_temporal_unica.csv`: registros datados, sem repetir artista e ID de gravação.
- `cobertura_por_decada.csv`: quantidade de registros datados em cada década.
- `cobertura_por_artista.csv`: quantidade total e cobertura de data/gênero por artista.
- `resumo.json`: progresso e contagens.
- `cache`: respostas públicas da API, usadas para retomada.

O CSV é atualizado ao final de cada execução ou interrupção tratada. Durante
a coleta, consulte o resumo ou o SQLite para ver o progresso mais recente.
`status=concluido` significa que todos os artistas foram processados, não que
todas as músicas encontraram correspondência.

## Data escolhida

A fonte principal é `first-release-date` da gravação no MusicBrainz.
Como a base agrupa versões, buscamos a menor data conhecida entre as gravações
aceitas do mesmo título e artista. O ID e o endereço da gravação escolhida
ficam salvos. Essa data é uma referência de lançamento conhecido, não o ano
de composição nem a garantia de primeiro lançamento histórico da música.

Campos principais:

- `data_lancamento`: texto da fonte, como `1980`, `1980-06` ou `1980-06-15`.
- `precisao_data`: `year`, `month` ou `day`, sem completar campos ausentes.
- `ano_lancamento` e `decada`: campos numéricos para análise temporal.
- `fonte_data`, `mbid_gravacao` e `metodo_correspondencia`: evidência do vínculo.

Nenhum ano é extraído de um título para servir como data. Anos entre
parênteses podem ser removidos apenas para melhorar a busca pelo nome.

## Gênero

São guardados separadamente os gêneros do artista e os da gravação, quando
cadastrados. `generos_usados` prioriza os da gravação e usa os do artista
quando necessário. `nivel_genero` e `fonte_genero` identificam a origem.
Os campos podem conter vários gêneros ou uma lista vazia. São informações
do cadastro consultado, sem inferir que o gênero era o mesmo em cada época.

## Correspondência e cobertura

Já temos identificadores de artista MusicBrainz para 136.428 registros,
de 4.730 artistas. Isso facilita a coleta, mas não garante data para todas
as músicas. Os demais artistas passam por uma busca de nome com origem BR;
nomes ambíguos ficam pendentes de confirmação.

O script baixa os catálogos por artista em páginas de até 100 gravações.
Compara nomes normalizados e títulos das versões que preservamos no LRCLIB.
Correções aproximadas exigem proximidade de duração. Títulos genéricos e
empates entre obras parecidas ficam para revisão. Medleys são sinalizados.

Estados dos registros:

- `encontrada_com_data`: vínculo aceito e data disponível.
- `encontrada_sem_data`: vínculo aceito, sem data na fonte.
- `revisar_correspondencia`: candidato encontrado, mas vínculo inconclusivo.
- `nao_encontrada`: catálogo consultado, sem candidato adequado.
- `sem_id_artista` ou `artista_ambiguo`: identidade ainda não resolvida.
- `catalogo_artista_indisponivel`: os IDs não retornaram catálogo válido.
- `pendente`: artista ainda não processado.

Não são percentuais calibrados de acerto. A cobertura real deve ser conferida
no resumo e nos arquivos por artista/década, sem extrapolar a amostra piloto.

No piloto, Marisa Monte teve data para 257 de 305 registros e MC Marks para
1 de 83. Portanto, a cobertura varia bastante. As ausências não indicam que
as músicas não existam; indicam falta de correspondência ou de informação na
fonte consultada. Essas músicas permanecem disponíveis para complementação.

## Exportar letras com os metadados

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py --exportar-dataset
```

Gera `dataset_letras_metadados.jsonl.gz`, com uma música por linha, incluindo
letra, metadados e pendências. Não chama a API. Para os experimentos por ano,
selecione registros com `status=encontrada_com_data`; os demais continuam
guardados para complementação.

`letra_sha256` permite agrupar cópias do mesmo texto em artistas diferentes.
Na separação de treino e teste, use esse grupo para evitar que uma mesma letra
apareça nos dois conjuntos. O código da rede neural não faz parte desta etapa.

Para exportar somente a seleção datada, agrupando títulos que apontaram para
a mesma gravação e artista no catálogo:

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py --exportar-temporal
```

Gera `dataset_temporal_unico.jsonl.gz`. A base completa permanece preservada
no outro arquivo e no SQLite. Essa deduplicação por catálogo não substitui
o agrupamento pelo hash da letra na divisão entre treino e teste.

## Testar ou refazer um artista

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py --artista 'Marisa Monte'
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py --artista 'Marisa Monte' --reprocessar
```

`--artista` pode ser repetido. `--reprocessar` refaz as correspondências usando
o cache existente; não atualiza automaticamente as respostas já baixadas.

## Fontes

- [API MusicBrainz, sem chave e com limite de consultas](https://musicbrainz.org/doc/MusicBrainz_API)
- [Licenças dos dados e atribuição ao MusicBrainz](https://musicbrainz.org/doc/About/Data_License)
- [Termos do Spotify, que restringem uso de conteúdo da plataforma em ML/IA](https://developer.spotify.com/terms)

Os metadados desta coleta vêm do MusicBrainz, e as letras continuam vindo do
LRCLIB. Não foram feitas consultas à API do Spotify nesta etapa.
