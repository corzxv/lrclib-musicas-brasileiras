# Letras brasileiras no LRCLIB

Projeto da disciplina de Redes Neurais. Extração de letras
em português de artistas associados ao Brasil, a partir do dump SQLite do LRCLIB.

## Resultado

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

## Executar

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

Bancos SQLite, letras, modelo, caches e ambiente Python ficam fora do Git.
O repositório guarda o código, o catálogo consolidado, a documentação e os resumos.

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

## Preparação para o treino

Os 17.239 grupos foram divididos em treino, validação e teste para prever o
período informado no Kaggle pela letra. Cada artista e cada texto normalizado
idêntico ficam em um único conjunto. Veja [PREPARAR_TREINO.md](PREPARAR_TREINO.md)
para as contagens e os comandos.

## Primeiro modelo

O piloto compara a faixa mais frequente, uma regressão logística e uma rede MLP.
As entradas usam apenas a letra para prever o período cadastrado no Kaggle.
Veja [os resultados e o comando de reprodução](docs/treino/PILOTO.md).

## Evolução das letras no Colab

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
