# Descoberta de tópicos em letras de músicas brasileiras com BERTopic

## Problema e objetivo

**Pergunta de pesquisa.** Quais tópicos emergem das letras brasileiras em português da nossa base e o que os versos revelam sobre cada tópico?

O objetivo é descobrir padrões temáticos diretamente nas letras e avaliar se os agrupamentos sustentam uma interpretação. O piloto com MLP investigava se o vocabulário permitiria prever o período cadastrado de uma faixa. Neste estudo, a descoberta é não supervisionada e os agrupamentos são calculados só com o texto. Ano de catálogo orienta o balanceamento da amostra e pode embasar uma comparação posterior. Gênero fica disponível como contexto para interpretar certos tópicos.

## Adaptação da dissertação

Brandizzi (2026) estruturou o JuriDiscovery em oito etapas, da coleta de dados à exploração visual. A autora extraiu descrições e questões centrais de ementas, vetorizou esses textos com BERTimbau e descobriu tópicos com BERTopic. Depois, usou um modelo de linguagem para rotular, auxiliar na consolidação e resumir os agrupamentos. A qualidade dos tópicos foi estudada com experimentos de ablação e NPMI. O fluxo está na Figura 3.1 (p. 13), a extração e a interpretação estão nas seções 3.1.4 a 3.1.7 (p. 23–27) e a avaliação está na seção 4.3 (p. 33).

| Etapa no JuriDiscovery | Aplicação às letras |
| --- | --- |
| Obtenção de ementas | Reaproveitar as letras em português selecionadas no LRCLIB. |
| Extração estruturada e sumarização | Limpar marcações de transcrição e manter o texto dos versos. Medir o efeito de contar cada verso repetido apenas uma vez por letra. |
| Enriquecimento com metadados | Associar ano de catálogo e intérprete do cruzamento auditado. Gênero é um campo complementar. |
| Extração de tópicos | Gerar embeddings com um Transformer pré-treinado e aplicar BERTopic ao corpus de descoberta. |
| Rotulação | Propor um nome curto para cada tópico com base nas palavras-chave e letras representativas. |
| Agrupamento de tópicos | Consolidar tópicos quando os exemplos sustentarem a mesma interpretação, registrando as decisões. |
| Sumarização de tópicos | Descrever o assunto em uma frase e registrar o que caracteriza o grupo a partir dos exemplos. |
| Exploração dos resultados | Mostrar palavras-chave, exemplos de letras e tamanho dos tópicos. Explorar a distribuição por período ou gênero quando a cobertura justificar a comparação. |

O texto de cada letra é a entrada inicial porque repetições, gírias e imagens poéticas fazem parte do material estudado. A rotulação e a síntese podem começar pela revisão humana. Um LLM local pode sugerir nomes e descrições curtas por tópico, a partir das palavras-chave e de algumas letras representativas. O grupo confere as sugestões e registra as decisões de fusão. A sumarização de cada letra, mais próxima da etapa de preparação da dissertação, pode ser testada em um subconjunto fixo com revisão de fidelidade.

## Corpus e recorte inicial

A unidade operacional é uma letra normalizada distinta no recorte estudado. O piloto reaproveita os 17.239 grupos do cruzamento já auditado entre LRCLIB e Kaggle. O ano é o da faixa no catálogo e pode corresponder a uma regravação ou reedição. [Base brasileira e metadados](../BASE_METADADOS.md) · [Auditoria do cruzamento](auditoria/RELATORIO.md)

Para cada texto normalizado repetido, o preparo mantém um representante quando as ocorrências concordam em período. A regra exclui textos idênticos com ocorrências em faixas de ano distintas. Restaram 17.050 textos distintos. Destes, 1.095 têm sinalizações da auditoria e podem ser incluídos numa análise de sensibilidade. O corpus principal tem 15.955 letras elegíveis, sem filtro de gênero.

| Período de catálogo | Corpus principal | Amostra de descoberta |
| --- | ---: | ---: |
| 2000–2004 | 3.101 | 450 |
| 2005–2009 | 2.458 | 450 |
| 2010–2014 | 2.948 | 450 |
| 2015–2019 | 3.770 | 450 |
| 2020–2023 | 3.678 | 450 |

A amostra de descoberta tem 2.250 letras de 580 artistas, com até 10 letras do mesmo intérprete por período. A semente 20261126 torna a seleção reproduzível. Qualquer gráfico de frequência por período deve usar o corpus principal, com os respectivos denominadores, pois a amostra foi balanceada para descobrir tópicos.

## Experimento e avaliação

1. **Descoberta.** Gerar embeddings com o Transformer pré-treinado Multilingual E5 Small. Para letras acima do limite de entrada, combinar os vetores dos blocos de texto em um vetor por letra. O BERTopic usa UMAP para reduzir as dimensões, HDBSCAN para formar os grupos e c-TF-IDF para destacar termos característicos de cada grupo. [Artigo do BERTopic](https://arxiv.org/abs/2203.05794) · [Ficha do modelo E5](https://huggingface.co/intfloat/multilingual-e5-small)
2. **Comparação.** Ajustar TF-IDF + NMF, que o projeto já usava, à mesma amostra. Testar também duas entradas para o BERTopic, uma com o texto limpo e outra com cada verso idêntico contado uma vez por letra. Manter fixos os registros, o encoder e os parâmetros do agrupamento nessa comparação.
3. **Interpretação.** Ler exemplos representativos e exemplos sorteados de cada grupo. Registrar um nome curto, os elementos das letras que sustentam o nome e se o grupo é um tema, um padrão de vocabulário ou uma mistura de assuntos. Uma segunda leitura independente permite verificar a consistência da interpretação. Examinar também uma amostra da categoria `-1`, que reúne letras sem atribuição pelo HDBSCAN.
4. **Avaliação.** Registrar a quantidade de grupos, a proporção de letras agrupadas e a concentração por intérprete. Comparar a coerência com NPMI, usando a mesma quantidade de termos por tópico, janela de contexto e corpus de referência. A leitura dos exemplos dá evidência direta sobre a interpretação de cada grupo.
5. **Análise complementar.** Com os tópicos revisados, é possível aplicar o mesmo modelo ao corpus principal e comparar a proporção de letras por tópico em cada período. O denominador inclui as letras sem atribuição, cujo percentual aparece junto dos demais. A atribuição representa o tópico principal inferido. Para comparações por período, conferir a influência de intérpretes que aparecem em apenas uma faixa.

## Implementação e entregas

O preparo do corpus já pode ser reproduzido com a base cruzada e a auditoria local:

```powershell
.\.venv\Scripts\python.exe .\preparar_corpus_topicos.py
```

O arquivo local `resultados_topicos/descoberta/corpus_topicos.jsonl.gz` inclui o texto limpo, identificadores e metadados. O campo `descoberta` marca a amostra, e `motivos_revisao` vazio identifica o corpus principal. O arquivo contém letras e fica fora do Git.

Para instalar as dependências em um ambiente separado e rodar o primeiro piloto em CPU, sorteie 100 letras por período dentro da amostra de descoberta:

```powershell
.\.venv\Scripts\python.exe -m venv .tmp\venv_bertopic
.\.tmp\venv_bertopic\Scripts\python.exe -m pip install --extra-index-url https://download.pytorch.org/whl/cpu "bertopic==0.17.4" "transformers<5"
.\.tmp\venv_bertopic\Scripts\python.exe .\descobrir_topicos.py --por-periodo 100 --saida resultados_topicos/descoberta/piloto_500
```

O script salva `topicos.csv` e `exemplos_topicos.csv` na pasta de saída. Para ler as letras selecionadas para o tópico 0, por exemplo:

```powershell
.\.venv\Scripts\python.exe -X utf8 .\descobrir_topicos.py --ver-topico 0 --saida resultados_topicos/descoberta/piloto_500
```

A entrega principal é um catálogo de tópicos com nomes, descrições e evidências apoiadas na revisão das letras.

## Resultados do piloto

O [relatório do piloto](RESULTADOS_PILOTO_TOPICOS.md) traz o catálogo provisório dos cinco grupos, a leitura de 45 letras e as limitações observadas.

A [análise da base completa no Colab](COLAB_EVOLUCAO_TOPICOS.md) usa as 500 letras do piloto para ajustar os tópicos e aplica o modelo aos 137.332 grupos, com gráficos ao longo do tempo e cobertura por fonte de data.

O experimento com a base datada descobre tópicos diretamente nesse recorte. Letras fora dos grupos do HDBSCAN ficam com o código de ruído `-1`, conforme o desenho adotado no resultado final do JuriDiscovery. As tabelas e o gráfico de cobertura mostram quanto ruído ocorreu em cada período.

## Referência metodológica

BRANDIZZI, Loreane Evelyn Nazareth. *JuriDiscovery: Análise Automatizada da Judicialização de Políticas Públicas com Inteligência Artificial, Aplicada ao Microempreendedor Individual*. 2026. Dissertação (Mestrado Profissional em Computação Aplicada), Universidade de Brasília, Brasília, 2026.
