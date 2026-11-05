# Referência de artistas

`artistas_br.json` contém as 18.857 entidades usadas na primeira versão.
Inclui nomes, aliases, IDs e links das fontes Wikidata e MusicBrainz.

No Wikidata, a consulta usou cidadania ou origem Brasil e identificador musical.
No MusicBrainz, usou `country=BR` na entidade artista, que indica associação
ao país. O script `preparar_artistas_br.py` registra a consulta e reproduz a coleta.

O catálogo é incompleto e pode conter homônimos. Ele fica congelado nesta versão
para preservar o critério da execução. As respostas brutas e caches não são versionados.
