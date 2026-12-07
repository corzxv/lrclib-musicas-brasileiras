# O que dizem as letras brasileiras, 1970–2026

Projeto da disciplina de Redes Neurais da UnB. O estudo investiga como os
assuntos das letras variam no catálogo ao longo do tempo. O recorte final usa
**34.528 registros, 29.376 textos distintos e 1.064 artistas**, de 1970 a 2026.
As letras vieram do LRCLIB e os anos de catálogo vieram do MusicBrainz ou
do Kaggle. Cada registro corresponde a um par artista e título-base.

## Comece por aqui

| Material | O que contém |
| --- | --- |
| [Dashboard público](https://letras-brasileiras-1970-2026.felipemcordeiro21.chatgpt.site) | Explore os achados, busque músicas no mapa, compare temas e fontes, veja Música e Sociedade e baixe os materiais. |
| [Apresentação editável](apresentacao/O_que_dizem_as_letras_brasileiras_1970_2026.pptx) | 120 slides com método, mapas por grupo, séries, exemplos e fontes externas. |
| [Código do dashboard](apresentacao/dashboard/) | HTML, CSS, JavaScript e preparação dos dados agregados do painel publicado. |
| [Relatório metodológico](output/pdf/Relatorio_metodologico_letras_1970_2026.pdf) | Preparação das letras, comparação de ajustes, revisão do ruído e interpretação das tendências. |
| [Colab de reprodução](Reproduzir_Estudo_1970_2026_Colab.ipynb) | Recria os gráficos do recorte final usando as atribuições e os dados já calculados. |
| [ZIP do estudo](materiais/estudo_letras_1970_2026.zip) | Código, instruções, atribuições, painel, GIFs e tabelas em um pacote para baixar. |
| [Insumos de modelagem](materiais/insumos_privados_modelagem_1970_2026.zip) | Letras do recorte, metadados mínimos, versões e instruções para repetir o ajuste. |
| [Arquivos para um Projeto do ChatGPT](materiais/chatgpt/) | Contexto da pesquisa, código para consulta, dados dos slides e relatório. |

## Método e resultados

A metodologia adapta *JuriDiscovery*, dissertação de Loreane Evelyn Nazareth
Brandizzi (UnB, 2026). O encoder multilíngue E5 representa o texto. UMAP e
HDBSCAN formam agrupamentos por vizinhança e densidade. c-TF-IDF e exemplos
ajudam a interpretar os grupos. Uma projeção UMAP separada gera os mapas em
duas dimensões. As proporções usam todos os registros da faixa, inclusive
o ruído. A faixa final cobre 2020 a 2026.

A análise integral revisada tem seis grupos e 35,71% no ruído. O ensaio com
até cinco versos distintos tem dez grupos e 78,91% no ruído. No ensaio,
**Dança e festa passa de 0,99% a 3,90%** e **Água e paisagens passa de
3,98% a 0,92%** entre as duas pontas do recorte. As direções se mantêm em
recortes alternativos. A evolução de Fé e louvor depende da fonte do ano.
A triagem encontra mais sinalizações de conteúdo sexual na faixa recente.
Para criminalidade e violência, a evolução temática ficou inconclusiva.

- [Guia de resultados e exemplos](resultados_topicos/exploracao_visual/LEIA-ME.md)
- [GIF dos mapas](resultados_topicos/exploracao_visual/mapas_dos_topicos.gif)
- [GIF de Dança e festa e Água e paisagens](resultados_topicos/exploracao_visual/danca_e_paisagens.gif)
- [Dados dos gráficos e dos 120 slides](scripts_visuais/dados_deck_120.json)
- [Atribuições, comparações e decisões da revisão](resultados_topicos/revisao_metodologica/)

## Reprodução

Baixe o notebook de reprodução e o ZIP do estudo e abra o notebook no
Google Colab. A primeira célula de execução pede o ZIP. O notebook
reconstrói os gráficos a partir dos CSVs versionados. Na cópia local
extraída, execute os comandos da pasta do projeto.

```text
python -m pip install -r requirements-visuais.txt
python scripts_visuais/gerar_exploracao_visual.py
```

O ZIP de insumos contém `LEIA-ME-INSUMOS.md` para executar a modelagem a
partir das letras. Os scripts [revisar_topicos.py](revisar_topicos.py) e
[auditar_reatribuicao_topicos.py](auditar_reatribuicao_topicos.py) registram
os ensaios e a revisão integral. O código dos gráficos, do painel e da
apresentação está em [scripts_visuais](scripts_visuais/).

## Rodadas anteriores

- [Proposta de pesquisa](docs/PROPOSTA_PESQUISA.md) e [piloto com 500 letras](docs/RESULTADOS_PILOTO_TOPICOS.md)
- [Notebook de evolução sobre a base ampla](Topicos_das_Letras_no_Tempo_Colab.ipynb) e [guia de execução](docs/COLAB_EVOLUCAO_TOPICOS.md)
- [Notebook de ajuste da base datada](Topicos_Base_Datada_Colab.ipynb), [resultados](docs/RESULTADOS_BASE_DATADA.md) e [visuais da rodada anterior](docs/PRODUTO_FINAL_TOPICOS.md)

```powershell
.\.venv\Scripts\python.exe .\preparar_corpus_topicos.py
```

O comando usa o cruzamento e a auditoria descritos abaixo e salva o corpus
local em `resultados_topicos/descoberta/corpus_topicos.jsonl.gz`. O script
`descobrir_topicos.py` executa o piloto e gera a lista de tópicos e de letras
para revisão.

## Base de letras do LRCLIB

| Medida | Quantidade |
| --- | ---: |
| Faixas analisadas | 33.714.178 |
| Registros com português consistente | 499.960 |
| Registros com artista na referência brasileira | 335.971 |
| Grupos finais de música e artista | 137.332 |
| Artistas na base final | 4.788 |

Os [relatórios e resumos da execução](docs/resultados_brasileiros/RELATORIO_FINAL.md)
estão incluídos nesta versão.

## Como fizemos

1. Testamos um filtro pelo título, mas a auditoria encontrou muitos falsos positivos.
2. Percorremos o dump inteiro e classificamos a letra com fastText `lid.176.bin`.
3. Exigimos pelo menos 60 palavras, score de português >= 0,90 no agregado e
   >= 0,80 em cada uma de três partes da letra.
4. Cruzamos nomes e aliases com uma referência Wikidata/MusicBrainz de 18.857 artistas.
5. Agrupamos versões por artista e título-base. Dúvidas de idioma, origem e
   conflitos de letra ficaram separados da base principal.

O filtro é automático. A referência não cobre todos os artistas brasileiros
e a correspondência por nome pode ter homônimos.

## Executar a extração do LRCLIB

Requer Python 3.11 ou superior e o dump original disponível no computador.
No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\extrair_base_brasileira.py --banco 'D:\TCC_LRCLIB\lrclib-db-dump-20261012T090639Z.sqlite3' --processos 8
```

O modelo é baixado na primeira execução. O catálogo de artistas utilizado já
está incluído. Os resultados são salvos em `resultados_brasileiros`. Para retomar
uma execução interrompida, repita o comando.

## Arquivos

- `extrair_base_brasileira.py`: processamento completo e agrupamento.
- `preparar_artistas_br.py`: coleta das referências públicas de artistas.
- `enriquecer_musicbrainz.py`: datas de lançamento e gêneros, com cache e retomada.
- `cruzar_spotify_lrclib.py`: cruzamento local do CSV Kaggle com as letras brasileiras.
- `auditar_base.py`: conferência de anos e distribuição por período, gênero e artista.
- `extrair_por_titulo.py` e `diagnosticar_selecao.py`: primeira abordagem e auditoria.
- `test_*.py`: testes de seleção, retomada e agrupamento.
- [EXECUTAR_BASE_BR.md](EXECUTAR_BASE_BR.md): instruções detalhadas.

O dump SQLite, os caches, os modelos baixados e os ambientes Python ficam
fora do Git. Para reproduzir a modelagem, o repositório privado inclui o
recorte de letras de 1970 a 2026 no ZIP de insumos.

## Datas e gêneros

Para os metadados do experimento, usamos MusicBrainz. A base inteira é mantida,
com datas ausentes sinalizadas e fontes registradas. Não exige chave de API.

```powershell
.\.venv\Scripts\python.exe .\enriquecer_musicbrainz.py
```

Veja [COLETAR_METADADOS.md](COLETAR_METADADOS.md) para consulta do andamento,
exportação das letras com os metadados e critérios de correspondência.

## Cruzamento com o CSV Kaggle

O cruzamento usa artista, título e duração das versões aprovadas. Preserva o CSV
inteiro com os status e gera uma linha por grupo de música e artista.
Foram encontradas 18.557 faixas, reunidas em 17.239 grupos de 1.045 artistas.

```powershell
.\.venv\Scripts\python.exe .\cruzar_spotify_lrclib.py
```

Veja [CRUZAR_BASES.md](CRUZAR_BASES.md) para os arquivos gerados, critérios e
limitações dos anos e gêneros informados no CSV.

## Auditoria para o primeiro experimento

A auditoria preserva os 17.239 grupos e registra as divergências de datas.
As cinco faixas têm de 2.712 a 3.979 grupos. Os anos representam o cadastro do
Kaggle e podem refletir relançamentos de letras antigas.

```powershell
.\.venv\Scripts\python.exe .\auditar_base.py
```

Veja [AUDITAR_BASE.md](AUDITAR_BASE.md) para consultar o relatório, gráficos e
casos sinalizados. Não há treinamento de rede nesta etapa.

## Preparação do piloto anterior de previsão por período

Os 17.239 grupos foram divididos em treino, validação e teste para prever o
período informado no Kaggle pela letra. Cada artista e cada texto normalizado
idêntico ficam em um único conjunto. Veja [PREPARAR_TREINO.md](PREPARAR_TREINO.md)
para as contagens e os comandos.

## Resultados do piloto de previsão por período

O piloto compara a faixa mais frequente, uma regressão logística e uma rede MLP.
As entradas usam apenas a letra para prever o período cadastrado no Kaggle.
Veja [os resultados e o comando de reprodução](docs/treino/PILOTO.md).

## Análises exploratórias anteriores no Colab

O [notebook](Evolucao_das_letras_Colab.ipynb) mostra a distribuição de perfis
de vocabulário ao longo dos anos, dentro de sertanejo, samba e forró. Também
inclui o treino da rede MLP do piloto como opção. Veja [o relatório e as
instruções de execução](docs/contexto/RELATORIO.md).

O [recorte histórico de 1970 a 2026](docs/historico/ESTUDO_1970_2026.md) registra
a disponibilidade de datas de composição, fontes e exemplos vinculáveis ao LRCLIB.

A [base brasileira consolidada](BASE_METADADOS.md) reúne todos os 137.332 grupos
com os anos e as listas de gêneros encontrados até agora, com a fonte de cada campo.

O [piloto de classificação de temas no Colab](PILOTO_TEMAS_COLAB.md) prepara
uma amostra de 360 letras e o fluxo de anotação e avaliação por tema.
