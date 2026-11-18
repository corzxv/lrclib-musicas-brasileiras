# Conferir anos e distribuição

O script `auditar_base.py` confere a base cruzada sem alterar as origens.
Não treina modelos, não exclui músicas e não corrige datas automaticamente.

No PowerShell, dentro da pasta do projeto:

```powershell
.\.venv\Scripts\python.exe .\auditar_base.py
```

Para incluir os gráficos:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements_analise.txt
.\.venv\Scripts\python.exe .\auditar_base.py --graficos
```

A auditoria sem gráficos usa somente a biblioteca padrão do Python. Os gráficos
usam matplotlib. Também aceita `--base`, `--musicbrainz` e `--saida`.
Se o CSV local do MusicBrainz não existir, a comparação parcial fica ausente.

## Consultar

Abra `resultados_auditoria/RELATORIO.html`, que reúne o texto, tabelas e os gráficos
incorporados. O arquivo funciona sem internet. Há também uma versão em Markdown.

| Arquivo | Conteúdo |
| --- | --- |
| `resumo.json` | Indicadores, critérios e identificação das origens. |
| `distribuicao_por_ano.csv` | Contagem e artistas por ano. |
| `distribuicao_por_periodo.csv` | Cinco faixas, com participação e média por ano. |
| `distribuicao_por_genero.csv` | Contagem por gênero representante do Kaggle. |
| `distribuicao_por_artista.csv` | Contagens por artista e período. |
| `genero_por_periodo.csv` | Contagens e participação de cada gênero em cada faixa. |
| `conferencia_anos.csv` | Uma linha por grupo, com anos observados e motivos de revisão. |
| `casos_para_revisao.csv` | Somente os grupos com algum sinal de revisão. |
| `textos_repetidos.csv` | Hashes de texto normalizado compartilhados por grupos. |
| `comparacao_musicbrainz.csv` | Datas do piloto anterior, quando disponíveis, com fonte e método. |
| `figuras/` | Gráficos PNG e SVG. |

Os CSVs usam UTF-8 com BOM e ponto e vírgula. As listas são JSON dentro de campos
CSV. Não há letras completas nesses arquivos de auditoria.

## Critérios e resultado

A unidade principal é o grupo de artista e título-base da extração anterior.
As distribuições usam o ano e o gênero representantes do Kaggle, com uma
contagem por grupo. Não expandem as listas de anos ou gêneros para somar músicas.

Foram conferidos os 17.239 grupos. Há 985 grupos com vários anos observados e
701 que atravessam as faixas propostas. Sertanejo, samba e forró somam 82,4%.
O relatório separa consistência interna de comprovação histórica das datas.

Os 1.246 grupos sinalizados não são erros confirmados. Os demais também não
recebem garantia de data original. A comparação MusicBrainz cobre apenas 177
grupos de dois artistas e pode associar versões diferentes da mesma música.
É uma referência parcial para revisar os rótulos, sem substituir o ano do Kaggle.

Para o primeiro piloto, os períodos são 2000-2004, 2005-2009, 2010-2014,
2015-2019 e 2020-2023. A última faixa tem quatro anos. A interpretação deve
considerar o ano informado na fonte, que pode ser de relançamento.

O [relatório e os resultados resumidos](docs/auditoria/RELATORIO.md) ficam no Git.
As tabelas por registro ficam apenas na pasta local de resultados.
