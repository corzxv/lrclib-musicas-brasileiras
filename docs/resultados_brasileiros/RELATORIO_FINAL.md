# Resultado final da base brasileira

A varredura das 33.714.178 faixas foi concluída. As contagens do
SQLite e do CSV foram conferidas e coincidem com o resumo da execução.

| Etapa | Quantidade |
| --- | ---: |
| Faixas analisadas | 33.714.178 |
| Registros com português consistente na letra e nos trechos | 499.960 |
| Destes, com artista associado à referência BR | 335.971 |
| Versões brasileiras em grupos aprovados | 331.849 |
| Grupos finais por música e artista, no CSV | 137.332 |
| Artistas identificados na base principal | 4.788 |
| Grupos com conflito de letra, separados da base principal | 593 |
| Português com origem não resolvida ou identidade ambígua | 163.989 |

Os 331.849 registros de origem em grupos
aprovados foram representados por 137.332 linhas.
Os 4.122 registros de origem dos 593 grupos
com conflito continuam no banco para revisão. Nenhuma chave `musica_id`
aparece duplicada na visão principal. Isso não prova que todas as variações
possíveis de uma mesma música foram reconhecidas.

O intervalo registrado entre o início e o fim da execução foi de
1 hora, 13 minutos e 29 segundos.

## Verificação de conteúdo

Foram lidos 25 trechos iniciais sorteados da base principal, com até 320
caracteres cada. Todos tinham texto predominantemente em português. Os IDs
estão em `conferencia_final.json`. Esta é uma checagem inicial: não representa
medição de precisão do corpus inteiro e não confirma a identidade ou origem
de todos os artistas.

Consultas pelos nomes canônicos Madonna, Ray Charles, Kenny Chesney, Mac Miller,
Eminem, LL Cool J, King Gizzard & The Lizard Wizard, Mariza e Carminho não
retornaram registros na base principal.

Ainda há títulos com números de faixa, grafia incompleta, participações,
texto promocional e medleys. Exemplos observados na amostra: título começando
com `18.`, `Caada` e um título com `Clipe Oficial`. A busca no Spotify deve
normalizar esses casos e conferir artista, álbum e duração; os dados originais
e os mapas de versões precisam ser preservados. Os grupos são uma aproximação
operacional de música/artista, não identificadores definitivos de composições.

## Critério usado

O título não participa da seleção de idioma. São exigidas pelo menos 60
palavras, português com score mínimo de 0,90 no agregado e 0,80 em cada uma
de três partes da letra. O recorte BR usa nomes/aliases e, em participações,
o artista principal, cruzados com a referência Wikidata/MusicBrainz.
Nomes ambíguos e origens não resolvidas ficam fora da base principal.
O campo de país do MusicBrainz indica associação ao Brasil, não certificação
legal de nacionalidade. Correspondências por nome ainda podem ter homônimos.

Há 3.172.849 registros de revisão de idioma no dump inteiro. Eles
incluem todas as línguas com texto curto, misto ou confiança insuficiente;
não são 3.172.849 letras provavelmente em português.

## Arquivos para usar

- `musicas_brasileiras.csv`: 137.332 linhas de
  dados, agrupadas, com títulos, artistas, álbuns, scores, IDs e fontes.
- `base_brasileira.sqlite3`: visão `base_brasileira` com as letras completas;
  tabela `portugues` com todas as versões e origens pendentes.
- `resumo.json`: contagens e configuração da extração.
- `conferencia_final.json`: reconciliação e IDs da amostra inspecionada.

A base principal para o próximo cruzamento é a visão `base_brasileira`:

```sql
SELECT musica_id, titulo, titulo_base, artista_canonico, album, duracao,
       letra, artista_ref, spotify_ids
FROM base_brasileira;
```

O próximo enriquecimento pode usar o ano de lançamento do álbum no Spotify,
conforme o recorte combinado, e gênero somente quando estiver disponível.
Nenhuma consulta ao Spotify foi realizada nesta verificação.
