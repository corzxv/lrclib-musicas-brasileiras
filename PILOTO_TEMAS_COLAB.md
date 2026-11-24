# Primeiro piloto de temas no Colab

Para rodar com as classificações preliminares já prontas, abra
`resultados_piloto_temas/Treino_de_Temas_Colab.ipynb`, execute as duas primeiras
células de código e envie `resultados_piloto_temas/pacote_treino_colab.zip`.
Execute a última célula para treinar. O pacote preserva 35 respostas humanas e
inclui 325 rótulos do assistente. Se você corrigir alguma letra depois, a
resposta humana tem prioridade. O modo exploratório mede concordância com os
rótulos disponíveis em artistas reservados.

1. Abra `Piloto_de_Temas_Colab.ipynb` no Google Colab e use o ambiente padrão de CPU.
2. Execute as duas células de código iniciais e envie `amostra_temas_colab.zip` quando solicitado. O ZIP está em `resultados_piloto_temas` e contém as letras da amostra.
3. Execute a célula **Anotar letras**. Comece com dez. Digite os números dos temas aplicáveis, separados por espaço. Por exemplo, `1 3` marca romance e flerte ou intimidade. Digite `0` quando nenhum tema se aplicar, `?` para pular ou `s` para encerrar a rodada.
4. Para guardar o progresso, remova o `#` de `baixar_rotulos()` e rode essa célula. Em outra sessão, envie o mesmo ZIP, carregue a amostra e use `restaurar_rotulos()` com o CSV salvo. Use apenas a linha da ação desejada.
5. A célula final pede 120 letras anotadas de pelo menos 12 artistas, incluindo 24 anotações sem sugestões, de pelo menos 8 artistas. A meta de 360 cobre as seis faixas, com 15 letras por gênero e período. Baixe `metricas_piloto_temas.json` pelo painel de arquivos para guardar os resultados.

Se tiver recebido um `pacote_revisao_colab.zip`, envie esse ZIP na etapa 2. Ele
carrega a amostra, o progresso anterior e o lote de sugestões. Pressione Enter
para aceitar a sugestão ou digite os temas corretos. Digite `0` se nenhum dos
seis temas se aplicar. Só depois de confirmar ou corrigir uma resposta ela
entra no CSV. Para retomar em outra sessão, use novamente o pacote de revisão
e restaure o CSV mais recente. Assim o notebook identifica as anotações que
receberam sugestões e reserva para o teste as respostas independentes.

O piloto pergunta quais temas estão presentes em cada letra. Uma letra pode receber vários rótulos ou nenhum. Os seis temas iniciais são romance, desilusão, flerte ou intimidade, vida rural, festa ou bebida e protesto. As descrições aparecem junto da anotação. Ano, artista e gênero ficam ocultos durante a revisão.

A amostra de trabalho contém 360 letras de 150 artistas, de 1970 a 2026, com MPB, samba, sertanejo e rock. Cada texto normalizado aparece uma vez. A seleção busca diversificar os artistas dentro de cada faixa e gênero. Ano e gênero guardam os indicadores de origem do catálogo. Essa amostra balanceada serve para revisar e treinar as categorias. Para estimar frequência histórica, será necessário aplicar o modelo avaliado a um recorte apropriado do corpus.

A rede MLP é comparada com uma regressão logística e uma referência de classe mais frequente. A entrada é só a letra. Os dois modelos aprendem com a frequência original das classes no treino. Os artistas de teste ficam separados dos de treino e o vocabulário é aprendido no treino. O relatório mostra precisão, revocação, F1 e quantidade de positivos e negativos por tema. Temas com menos de três exemplos de um dos lados em treino ou teste ficam marcados como insuficientes. Os resultados desta divisão inicial são exploratórios.

O [resultado exploratório](docs/treino/piloto_temas_exploratorio.json)
se baseia nas 360 letras. A divisão reuniu 259 letras de 112 artistas no treino e
101 de 38 artistas no teste. O assistente participou da rotulagem das 101 letras
de teste. A MLP obteve F1 de 0,68 para romance, 0,54 para desilusão e 0,15 para
flerte ou intimidade. O F1 ficou em zero para vida rural, festa ou bebida e
protesto. O estudo de frequência por período depende de avaliação em rótulos
humanos independentes e de uma análise do desempenho por tema e recorte.

Mantenha privado o ZIP com as letras. O notebook pode ser compartilhado sem os dados e sem as saídas da célula que mostra as letras. Guarde o mesmo ZIP enquanto estiver anotando, para que os IDs coincidam entre sessões.

Para recriar a amostra e o notebook a partir da base consolidada, execute na pasta do projeto:

```powershell
.\.venv\Scripts\python.exe .\piloto_temas.py
```
