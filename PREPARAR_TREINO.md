# Base para o primeiro experimento

A tarefa do piloto é prever, pela letra em português, a faixa do ano informado no Kaggle. Esse ano corresponde à versão representante do cruzamento e pode refletir um relançamento. A avaliação mede desempenho para esse rótulo de catálogo.

| Período | Treino | Validação | Teste |
| --- | ---: | ---: | ---: |
| 2000 a 2004 | 2.737 | 342 | 342 |
| 2005 a 2009 | 2.170 | 271 | 271 |
| 2010 a 2014 | 2.652 | 332 | 331 |
| 2015 a 2019 | 3.183 | 398 | 398 |
| 2020 a 2023 | 3.050 | 381 | 381 |
| Total | 13.792 | 1.724 | 1.723 |

Os conjuntos têm 837, 105 e 103 artistas, respectivamente. A divisão procura atingir 80%, 10% e 10% em cada faixa. Letras com o mesmo texto normalizado, inclusive quando associadas a artistas diferentes, ficam no mesmo conjunto. Todos os registros de um artista também ficam juntos. Quando uma letra liga dois artistas, o bloco inteiro é alocado em conjunto. A checagem considera o hash da extração e o hash recalculado após a limpeza. Variações de texto próximas com hashes diferentes podem escapar dessa checagem.

A limpeza remove marcas de tempo, marcadores conhecidos, URLs e espaços excedentes. Mantém acentos, pontuação, números e quebras entre versos. Os 17.239 grupos foram preservados, inclusive os 1.246 sinalizados na auditoria. Os motivos aparecem no manifesto, para comparar os resultados com e sem os casos sinalizados.

## Arquivos

Os resultados locais ficam em `resultados_treino/`.

| Arquivo | Uso |
| --- | --- |
| `treino.jsonl.gz` | Ajustar o vocabulário e o modelo. |
| `validacao.jsonl.gz` | Comparar configurações e escolher o modelo. |
| `teste.jsonl.gz` | Medir o resultado final em artistas reservados. |
| `manifesto.csv` | Consultar IDs, ano, artista, gênero, hashes e motivos de revisão por conjunto. |
| `resumo.json` | Consultar semente, origens e contagens por período e gênero. |

Cada linha JSON contém `letra` para entrada, `periodo` para o alvo e `musica_id_lrclib` para rastreabilidade. O manifesto pode ser usado para análise por gênero e artista. Use apenas a letra para ajustar o modelo do piloto. O vocabulário e outras transformações aprendidas com os dados devem ser ajustados no treino. Preserve o teste para depois da seleção de configurações.

## Reproduzir

Com a base cruzada e a auditoria prontas, execute no PowerShell:

```powershell
.\.venv\Scripts\python.exe .\preparar_treino.py
```

O script usa a biblioteca padrão. Aceita `--base`, `--auditoria`, `--saida` e `--semente`. A semente padrão `20261123` reproduz a divisão acima para as mesmas entradas. O código e os totais agregados ficam no Git. Os arquivos com letras ficam na pasta de resultados local.
