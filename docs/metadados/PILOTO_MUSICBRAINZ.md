# Piloto de datas e gêneros

Foram processados cinco artistas, com 1.338 registros da base LRCLIB.
A saída completa manteve as 137.332 músicas, inclusive as ainda pendentes.

| Artista | Registros | Com data | Com gênero |
| --- | ---: | ---: | ---: |
| Anitta | 215 | 188 | 215 |
| Bebel Gilberto | 110 | 100 | 110 |
| Luiz Gonzaga | 625 | 517 | 625 |
| MC Marks | 83 | 1 | 0 |
| Marisa Monte | 305 | 257 | 305 |
| Total | 1.338 | 1.063 | 1.255 |

Entre os registros datados, 771 pares de artista e ID de gravação eram distintos.
A seleção temporal separada agrupa esses vínculos repetidos sem apagar linhas
da base completa. A data preserva a precisão da fonte, inclusive quando só há ano.

Essa amostra foi escolhida para testar perfis diferentes de catálogo, não para
estimar a cobertura de todas as músicas. O contraste entre os artistas mostra
que a disponibilidade de metadados pode gerar viés. Registros sem data continuam
salvos para buscar outras fontes, caso seja necessário aumentar a cobertura.

## Verificações

- CSV completo com 137.332 linhas de dados e IDs sem duplicação.
- Nenhum ano aprovado em registros marcados como revisão ou não encontrados.
- Datas com precisão de ano mantidas com quatro caracteres, sem inventar mês/dia.
- Seleção temporal sem repetição de artista e ID de gravação.
- Testes de cache, retomada, identidade do artista, ambiguidade, precisão de data,
  preservação dos registros e exportação das letras.

Os dados e a API utilizados são do [MusicBrainz](https://musicbrainz.org/doc/MusicBrainz_API).
As letras continuam provenientes do LRCLIB. Nenhuma chamada ao Spotify foi usada.
