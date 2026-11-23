# Piloto de classificação por período

O modelo recebe uma letra em português e prevê uma das cinco faixas de 2000 a 2023. O alvo é o ano cadastrado no Kaggle para a versão representante. Essa data pode refletir um relançamento. O experimento mede a capacidade de prever esse rótulo de catálogo.

O vocabulário de palavras e pares de palavras foi ajustado nas 13.792 letras de treino com TF-IDF. A regressão logística e a rede com uma camada de 48 neurônios receberam a mesma representação. A referência escolheu sempre 2015 a 2019, a faixa mais frequente no treino. A melhor época da rede foi escolhida pelo F1 macro nos 1.724 exemplos de validação. A época 3 obteve o melhor resultado. A avaliação final usou 1.723 grupos de 103 artistas reservados.

| Modelo | Acurácia na validação | F1 macro na validação | Acurácia no teste | F1 macro no teste |
| --- | ---: | ---: | ---: | ---: |
| Faixa mais frequente | 23,09% | 0,0750 | 23,10% | 0,0751 |
| Regressão logística | 33,70% | 0,3232 | 31,80% | 0,3044 |
| Rede MLP | 33,76% | 0,3248 | 31,05% | 0,2959 |

A rede ficou ligeiramente à frente na validação e a regressão logística ficou ligeiramente à frente no teste. Ambos superaram a referência. O resultado vem de uma única divisão e a diferença entre os dois modelos é pequena. O F1 macro dá o mesmo peso às cinco faixas.

| Período | Grupos no teste | Acertos dentro da faixa, modelo linear | Acertos dentro da faixa, rede |
| --- | ---: | ---: | ---: |
| 2000 a 2004 | 342 | 39,2% | 36,3% |
| 2005 a 2009 | 271 | 15,9% | 14,4% |
| 2010 a 2014 | 331 | 20,2% | 20,8% |
| 2015 a 2019 | 398 | 35,4% | 32,4% |
| 2020 a 2023 | 381 | 42,8% | 45,7% |

A rede teve 21,0% de acerto nos 670 grupos rotulados como samba e 43,9% nos 456 rotulados como sertanejo. A distribuição de períodos também difere entre esses gêneros. Comparar períodos dentro de um mesmo gênero ajuda a investigar se o sinal vem do vocabulário temporal ou da composição do repertório. Os resultados ainda combinam esses efeitos. A presença de relançamentos limita a interpretação histórica, inclusive entre os registros que ficaram sem alerta de data na auditoria.

## Reproduzir

Use Python 3.13 e os conjuntos preparados conforme [PREPARAR_TREINO.md](../../PREPARAR_TREINO.md). No PowerShell, dentro da pasta do projeto:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements_treino.txt
.\.venv\Scripts\python.exe .\treinar_piloto.py
```

O piloto usa a CPU. Os arquivos locais ficam em `resultados_piloto_rede/`. `metricas.json` inclui as matrizes de confusão, o desempenho por classe e os recortes por gênero e sinalização de auditoria. `previsoes_teste.csv` contém os IDs e as previsões para inspeção. `modelo_rede.joblib` e `modelo_linear.joblib` contêm o classificador junto com o vetorizador, para aplicação local a letras novas.

Para a próxima análise, use os resultados por gênero e compare o vocabulário dentro dos mesmos gêneros ao longo das cinco faixas. Conserve as divisões para acompanhar o piloto e reserve uma nova avaliação independente se o resultado do teste orientar escolhas de modelo.
