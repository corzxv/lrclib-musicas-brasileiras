# Análise de tópicos da base completa no Colab

## Resultado da rodada recebida e ajuste do recorte

A rodada do Colab encontrou três tópicos nas 500 letras de ajuste e deixou 70 sem atribuição (14,00%). Aplicado à base inteira, o mesmo modelo deixou 113.224 dos 137.332 registros sem tópico (82,45%). Dentro da base com ano, foram 32.006 dos 36.179 (88,47%). Esses valores foram conciliados pelo ID da música nas tabelas do Colab.

A rodada seguinte ajustou o BERTopic diretamente aos 30.472 textos distintos dos 36.179 registros com ano, sem filtro de gênero. O [relatório da rodada datada](RESULTADOS_BASE_DATADA.md) reúne os sete grupos encontrados, a leitura dos exemplos e uma comparação dos períodos com os mesmos artistas. Para reproduzir, abra [Topicos_Base_Datada_Colab.ipynb](../Topicos_Base_Datada_Colab.ipynb) no Colab e use `resultados_topicos/colab/dados_topicos_datados_com_ruido.zip`.

Assim como na configuração final do JuriDiscovery, letras deixadas fora dos agrupamentos mantêm o código `-1`. O ruído é contabilizado no resumo e em um gráfico por período. As proporções dos tópicos também usam os registros com ruído no denominador. Essa cobertura ajuda a interpretar variações entre períodos.

## O que já foi feito

O BERTopic do piloto agrupou 500 letras. A leitura de 45 letras serviu para interpretar os grupos e registrar exemplos que fugiam do padrão. O notebook da base inteira ajusta o modelo nessas mesmas 500 letras e, na mesma execução, aplica os tópicos a todos os 137.332 grupos de música e artista da base existente. Textos limpos idênticos reutilizam a mesma atribuição. [Relatório do piloto](RESULTADOS_PILOTO_TOPICOS.md)

Já rodamos a referência TF-IDF + NMF para os 137.332 grupos. Ela encontrou 114.505 textos limpos distintos e deixou 15 grupos sem peso em qualquer componente. O ZIP de resultados da referência fica em `resultados_topicos/colab/referencia_nmf/resultados_nmf.zip`.

## Quais letras entram nas curvas

| Recorte disponível | Grupos | Uso |
| --- | ---: | --- |
| Base brasileira completa | 137.332 | Atribuição por letra e distribuição geral |
| Com ano consolidado | 36.179 | Contagem anual de todos os grupos datados, por fonte |
| Sem ano consolidado | 101.153 | Distribuição geral |
| Kaggle auditado | 15.955 | Série de ano de catálogo de 2000 a 2023 |
| MusicBrainz com ano de lançamento | 23.010 | Série histórica de lançamentos, com registros de 1941 a 2026 |

Um grupo pode aparecer nas duas fontes. Cada painel usa a definição de data da sua fonte. O MusicBrainz conta textos idênticos uma vez por ano na tabela anual e uma vez por década no gráfico. A quantidade de letras de cada faixa aparece abaixo do eixo e as tabelas incluem a quantidade de artistas dos registros. Os resultados descrevem o corpus, com cobertura desigual entre décadas. O ano de cadastro ou lançamento pode ser posterior à criação da letra. Gênero pode servir de contexto em uma análise complementar.

## Abrir no Colab

1. No [Google Colab](https://colab.research.google.com/), escolha **Arquivo → Fazer upload de notebook** e abra [Topicos_das_Letras_no_Tempo_Colab.ipynb](../Topicos_das_Letras_no_Tempo_Colab.ipynb).
2. Escolha uma GPU na configuração do ambiente para rodar o BERTopic. Se quiser rodar a referência lexical em CPU, selecione `nmf` na primeira célula.
3. Clique em **Executar tudo** e, quando solicitado, envie `resultados_topicos/colab/dados_evolucao_topicos_com_ruido.zip`. Compartilhe o notebook e os resultados conforme necessário. Guarde o pacote de entrada em uma sessão privada, pois contém as letras.
4. Baixe o ZIP de resultados. `atribuicoes.csv` tem uma linha por grupo da base. `topicos.csv` tem termos e tamanhos dos grupos. `por_ano.csv` e `por_periodo.csv` têm as séries dos recortes do gráfico. `por_ano_completo.csv` cobre todos os 36.179 grupos datados por fonte, incluindo versões e registros sinalizados. O BERTopic exporta os gráficos de tópicos e de ruído.

O cache local de embeddings permite rerodar a célula caso a sessão continue ativa. Para retomar em outra sessão, é possível ativar `CACHE_NO_DRIVE` na primeira célula. A opção grava os vetores no Drive da conta conectada. [Limites dos ambientes do Colab](https://research.google.com/colaboratory/faq.html)

## Reproduzir os arquivos localmente

```powershell
.\.venv\Scripts\python.exe .\preparar_evolucao_topicos.py
.\.venv\Scripts\python.exe .\gerar_colab_evolucao_topicos.py
.\.venv\Scripts\python.exe .\gerar_colab_base_datada.py
```

Os comandos reaproveitam as letras e os metadados salvos no projeto.
