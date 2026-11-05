# Revisão da seleção LRCLIB

A seleção por título é útil como uma primeira coleta de candidatas, mas não
atende ao recorte final de letras em português de artistas brasileiros.
Os registros originais foram preservados. Não foi gerada uma nova base final
com nacionalidade validada nesta etapa: o trabalho realizado foi diagnóstico
e teste de um critério melhor de idioma.

## O que foi verificado

A base atual tem 434.156 registros selecionados, dos quais 419.040 possuem letra
e não estão marcados como instrumentais. Existem 258.309 pares distintos de
nome de artista e título normalizado. Portanto, há 175.847 registros excedentes
nessa chave, antes de resolver grafias alternativas de artistas ou versões.
Isso não significa que os 258.309 pares correspondam a composições diferentes.

Exemplos reais recuperados da base, com scores do mesmo modelo fastText:

| Faixa | Artista | Score de português no título | Idioma mais provável da letra | Score da letra |
| --- | --- | ---: | --- | ---: |
| Anoxia | King Gizzard & The Lizard Wizard | 0,571 | Inglês | 0,952 |
| The Fever | Ray Charles | 0,533 | Inglês | 0,957 |
| We Do | Kenny Chesney | 0,590 | Inglês | 0,943 |
| Fever | Madonna | 0,822 | Inglês | 0,920 |
| Outro | Mac Miller | 0,689 | Inglês | 0,951 |

Os exemplos acima usaram o texto da letra, com espaços normalizados e limite
de 6.000 caracteres. Seus scores são evidências do diagnóstico automático,
não probabilidades calibradas ou validação humana do corpus inteiro.

## Teste na amostra

Foram sorteados 10.000 registros, sem reposição, dentre os 419.040 com letra,
usando semente 20261105. A amostragem foi por registro, incluindo repetições
de músicas. Ela não representa uma amostra de composições únicas.

O diagnóstico remove marcadores LRC, cabeçalhos entre colchetes e URLs, preserva
acentos e divide as palavras em três partes. Avalia cada parte e um agregado
distribuído pela letra, limitado a 900 palavras.

| Decisão automática | Registros | Percentual da amostra |
| --- | ---: | ---: |
| Português consistente pelo critério conservador | 7.510 | 75,10% |
| Outro idioma pelo critério do diagnóstico | 1.646 | 16,46% |
| Revisar: texto curto, misto ou confiança insuficiente | 844 | 8,44% |

Para o primeiro grupo, exigimos pelo menos 60 palavras, português com score
de pelo menos 0,90 no agregado e português com score de pelo menos 0,80 nas
três partes. Esses limites são uma proposta prática, ainda não calibrada por
validação manual. Para classificar como outro idioma, exigimos pelo menos
60 palavras, outro idioma com score de pelo menos 0,80 no agregado e nenhuma
das três partes com português como idioma mais provável.

Na amostra, 290 registros classificados como outro idioma tinham score de
português no título de pelo menos 0,90. Aumentar apenas o limiar do título
continuaria deixando passar erros. Este teste não mede acurácia e não verifica
a nacionalidade do artista. Ainda é necessária uma avaliação humana de uma
amostra da futura base aprovada para estimar a precisão real.

## Método recomendado

1. **Reaproveitar a seleção atual.** Validar o texto das 419.040 letras locais,
   em vez de voltar imediatamente aos 33 milhões de registros. Separar
   aprovação automática, descarte automático por idioma e revisão. Os casos
   de revisão ficam fora da base principal até serem resolvidos.

2. **Identificar artistas brasileiros por fonte externa.** Montar uma tabela
   de artistas com nome canônico, aliases, identificador Wikidata/MusicBrainz,
   país/origem, fonte e, quando disponível, ID de artista no Spotify. Pessoas
   podem usar evidência de nacionalidade/cidadania brasileira; grupos precisam
   de evidência de origem/formação no Brasil. Nome parecido ou letra em
   português não basta. Homônimos, colaborações e casos sem informação ficam
   pendentes. A definição operacional de colaboração brasileira deve ser
   registrada antes da inclusão automática de parcerias internacionais.

3. **Agrupar uma linha por artista e música.** Usar a identidade resolvida do
   artista e o título-base, ignorando o álbum. Remasterizações, reedições,
   coletâneas e versões ao vivo/acústicas podem pertencer ao mesmo grupo,
   conforme o recorte escolhido. Manter uma tabela de versões com todos os IDs
   LRCLIB, títulos originais, álbuns e durações. Guardar um texto representativo
   completo, preferindo uma versão de estúdio quando identificável. Se o mesmo
   artista e título tiverem letras incompatíveis, mandar o grupo para revisão,
   sem fundir automaticamente obras homônimas, paródias ou medleys. Intérpretes
   diferentes continuam separados, mesmo quando cantam a mesma composição.

4. **Enriquecer depois da limpeza.** Consultar o Spotify para as músicas
   agrupadas, usando artista identificado, título e, para confirmar a gravação,
   duração/álbum e ISRC quando houver. Os IDs das versões são preservados para
   resolver divergências sem fazer a base voltar a ter uma linha por reedição.

Se posteriormente for preciso ampliar a cobertura, os artistas brasileiros já
resolvidos podem ser procurados no dump completo e suas letras validadas sem
exigir título em português. A limpeza da seleção atual não recupera as músicas
que o primeiro filtro deixou de fora.

## Ano e gênero: limites da fonte

A documentação da faixa no Spotify define `album.release_date` como a data
do primeiro lançamento daquele álbum. Não é um campo de ano de composição
da obra. Também não se deve atribuir à composição a data de uma coletânea,
regravação ou remasterização encontrada por busca.

Convém guardar campos diferentes:

- `ano_lancamento_album_spotify`: conforme a resposta da API, com precisão e ID.
- `ano_primeiro_lancamento_conhecido`: somente quando houver evidência de
  lançamento original e sua fonte; uma aproximação temporal, não data de composição.
- `ano_composicao`: somente quando houver uma fonte que documente a composição;
  caso contrário, fica ausente.

O MusicBrainz distingue a obra (`Work`) de suas gravações e lançamentos, o que
ajuda a investigar a obra original, mas não garante uma data de composição
preenchida para todas as músicas. Na documentação consultada, o campo `genres`
do artista do Spotify está marcado como obsoleto (`Deprecated`). Além de ser
gênero do artista, e não necessariamente da música, sua disponibilidade no
acesso da aplicação deve ser testada antes de depender dele.

## Entregáveis da próxima etapa

- Base principal: uma linha por música/artista, com origem brasileira apoiada
  por fonte e letra aprovada pelo critério de idioma.
- Pendências: artistas sem identidade/origem resolvida, letras curtas ou mistas
  e grupos de versões com conflito.
- Mapa de versões: mantém a ligação da linha final com os registros originais.
- Metadados: campos de data separados, gênero com fonte, IDs e status da
  correspondência no Spotify.

## Arquivos deste diagnóstico

- `resumo_diagnostico.json`: contagens e método da amostragem.
- `amostra_classificada.jsonl`: 10.000 registros com os scores e decisões, sem
  reproduzir o texto das letras.
- O script `diagnosticar_selecao.py`, na pasta do projeto, reproduz o teste.

## Referências

- [Modelo de identificação de idiomas fastText](https://fasttext.cc/docs/en/language-identification.html)
- [Spotify: faixa e data do álbum](https://developer.spotify.com/documentation/web-api/reference/get-track)
- [Spotify: artista e campo genres](https://developer.spotify.com/documentation/web-api/reference/get-an-artist)
- [MusicBrainz: identidade e propriedades de artistas](https://musicbrainz.org/doc/Artist)
- [MusicBrainz: obra musical](https://musicbrainz.org/doc/Work)
- [Wikidata: país de cidadania](https://www.wikidata.org/wiki/Property:P27)
- [Wikidata: país de origem](https://www.wikidata.org/wiki/Property:P495)
- [Wikidata: ID de artista no Spotify](https://www.wikidata.org/wiki/Property:P1902)
