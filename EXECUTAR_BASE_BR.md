# Base de letras em português e artistas brasileiros

Esta etapa percorre todas as 33.714.178 faixas do dump original, usando a letra
mais recente de cada faixa. O título não participa da decisão de idioma.

## Executar no PowerShell

O ambiente Python e o modelo fastText já estão preparados nesta pasta.
A referência de artistas também foi baixada e fica em `referencias_artistas`.

```powershell
Set-Location 'C:\Users\Concursos Felipe\Documents\ChatGPT\Redes Neurais'
.\.venv\Scripts\python.exe .\extrair_base_brasileira.py --processos 8
```

O programa salva em `resultados_brasileiros`. Mostra o avanço aproximadamente
a cada dez segundos. A duração desta etapa é maior que a do filtro por títulos:
agora o conteúdo das letras é lido e classificado. O tempo depende do disco,
da quantidade de texto e da velocidade do computador.

Pode interromper com **Ctrl+C**. Repita o mesmo comando para continuar depois
do último lote salvo. O processamento de um lote interrompido é refeito.
Abra somente uma extração por pasta de saída.

Para usar menos CPU e memória, troque por `--processos 4` ou `--processos 2`.
É permitido mudar o número de processos, o tamanho do lote e o limite ao retomar.

### Conferir o andamento em outra janela

```powershell
.\.venv\Scripts\python.exe .\extrair_base_brasileira.py --resumo
```

O resumo também fica em `resultados_brasileiros\resumo.json`.
O resultado final tem `status` igual a `concluido`; `pausado` indica execução
parcial. O arquivo SQLite já recebe os registros ao longo da varredura; o
agrupamento de versões e o CSV final são gerados depois que a leitura termina.

### Execução limitada, se quiser testar antes

```powershell
.\.venv\Scripts\python.exe .\extrair_base_brasileira.py --processos 8 --limite 100000
```

`--limite` conta novas faixas nesta execução. Execute sem essa opção para
continuar com todas as restantes. Uma pasta `resultados_piloto_brasil` contém
o teste de desenvolvimento, com uma referência menor de artistas. Ela é
independente da pasta final `resultados_brasileiros`.

## Decisões de idioma

O critério é o mesmo aplicado à amostra auditada anteriormente:

- **Português consistente:** pelo menos 60 palavras, idioma `pt` com score
  mínimo de 0,90 no agregado e score mínimo de 0,80 em cada uma de três partes.
- **Outro idioma:** pelo menos 60 palavras, outro idioma com score mínimo de
  0,80 no agregado e nenhuma das três partes com português como primeira opção.
- **Revisar:** letras curtas, misturas ou confiança insuficiente para os
  critérios anteriores. Não entram automaticamente na base principal.
- **Instrumental** e **sem letra:** contabilizados separadamente.

Marcadores LRC, URLs e cabeçalhos entre colchetes são removidos para classificar.
O modelo recebe até 900 palavras distribuídas ao longo da letra, além das três
partes separadas, como no diagnóstico. As letras aprovadas são salvas completas.
O limite de palavras afeta a classificação, não o texto salvo.

Scores não são probabilidades calibradas de acerto. Este é um filtro automático
conservador, adequado ao recorte prático do projeto; não uma garantia de erro zero.

## Como o recorte brasileiro é aplicado

A referência combina:

- Wikidata: cidadania brasileira (`P27`) ou país de origem Brasil (`P495`),
  com identificador musical de artista do Spotify ou MusicBrainz.
- MusicBrainz: campo `country=BR` na entidade **artista**. Esse campo expressa
  associação do artista ao país e não uma certificação legal de cidadania.

O programa tenta o nome completo e os aliases da referência. Nomes que apontam
para múltiplas entidades ficam como ambíguos. Aliases muito curtos não são usados.
Quando o crédito inclui participações, tenta identificar o artista principal,
preservando primeiro nomes completos de duplas/bandas. Assim, uma colaboração
com artista principal brasileiro pode entrar, se a letra passar no filtro de
português; a nacionalidade de todos os convidados não é exigida.

A referência não contém todos os artistas brasileiros e nomes podem ter
homônimos. As letras em português sem correspondência não são declaradas
estrangeiras nem apagadas: ficam na tabela `portugues`, com `origem_status`
igual a `nao_resolvido` ou `ambiguo`, fora da seleção principal.

As fontes e os identificadores ficam no banco para consulta e posterior
cruzamento com o Spotify. Não há chamada de Spotify nesta etapa.

## Agrupamento de versões

A unidade final é **artista identificado + título-base**. Álbuns diferentes,
reedições e qualificadores reconhecidos como ao vivo, acústico e remasterização
não criam automaticamente outra linha. Títulos com nomes de obras diferentes
entre parênteses e medleys não são reduzidos indiscriminadamente.

Cada grupo escolhe uma letra representativa, preferindo versões sem qualificador
de versão e depois maior quantidade de palavras. Todos os registros de origem
continuam no banco. Comparações com forte diferença de vocabulário entre letras
do mesmo grupo marcam `conflito_letra=1`; o grupo sai do CSV principal e permanece
disponível para revisão. A comparação é uma heurística, não identificação
definitiva de composições.

## Arquivos e tabelas

Em `resultados_brasileiros`:

- `musicas_brasileiras.csv`: uma linha por grupo aprovado, com metadados,
  scores, quantidade de versões, fontes e IDs de artista disponíveis. Separador
  `;`, UTF-8 com BOM. As letras longas ficam no SQLite.
- `base_brasileira.sqlite3`: letras completas, classificações e metadados.
- `resumo.json`: andamento, contagens e critério da execução.

Tabelas/visão do SQLite:

- `base_brasileira`: visão da base principal, agrupada e com letra completa.
- `portugues`: todas as versões com português consistente, inclusive artistas
  sem origem resolvida. `grupo_id` liga as versões da seleção brasileira.
- `revisao_idioma`: IDs, metadados e scores dos casos de idioma inconclusivo.
  As letras desses casos podem ser buscadas no dump pelos IDs; não são copiadas.
- `musicas`: agrupamentos brasileiros e indicação de conflitos de letra.
- `artistas_referencia`: identidades e fontes dos artistas usados no filtro.
- `estado`: ponto de retomada e configuração.

Registros classificados como outro idioma, instrumentais e sem letra são
contabilizados no resumo, sem copiar milhões de textos descartados.

Exemplo de leitura da base final em Python:

```python
import sqlite3

conn = sqlite3.connect("resultados_brasileiros/base_brasileira.sqlite3")
for titulo, artista, letra in conn.execute(
    "SELECT titulo, artista_canonico, letra FROM base_brasileira"
):
    # Uma musica/artista por linha, com as versoes guardadas separadamente.
    pass
conn.close()
```

## Referência de artistas e reprodução

O script `preparar_artistas_br.py` reproduz a coleta pública. As respostas são
armazenadas em cache, com limite de consultas respeitado. As buscas MusicBrainz
são divididas por prefixos de identificador para respeitar o máximo de 500
resultados por busca. O catálogo consolidado é `referencias_artistas/artistas_br.json`.

```powershell
.\.venv\Scripts\python.exe .\preparar_artistas_br.py
```

Não regenere nem altere o catálogo durante uma varredura. A execução vincula a
retomada ao dump, ao modelo e à referência usados; se algum mudar, exige outra
pasta `--saida` para não misturar critérios. As extrações anteriores por título
continuam em suas pastas originais.

O dump é aberto somente para leitura, no modo imutável adequado a um arquivo
estático. Reserve espaço para as letras em português e os metadados de revisão;
a quantidade final é desconhecida. A leitura é por lotes e o cache é limitado.

## Próxima etapa

Depois da seleção, o cruzamento com o Spotify usará a data de lançamento do
álbum conforme combinado, com ID e fonte. Gênero será aproveitado somente
quando estiver disponível. Nenhuma dessas consultas é necessária para esta
varredura produzir a base de letras.

## Fontes

- https://fasttext.cc/docs/en/language-identification.html
- https://musicbrainz.org/doc/Artist
- https://musicbrainz.org/doc/MusicBrainz_API/Search
- https://www.wikidata.org/wiki/Property:P27
- https://www.wikidata.org/wiki/Property:P495
