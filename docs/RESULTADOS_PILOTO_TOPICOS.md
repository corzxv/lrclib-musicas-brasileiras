# Resultados do piloto de descoberta de tópicos em letras brasileiras

## Pergunta e método

Quais tópicos aparecem nas letras brasileiras em português da base e o que nos versos sustenta cada interpretação? O piloto usou 500 letras já disponíveis, sorteadas com 100 por faixa de ano cadastrado entre 2000 e 2023. O Multilingual E5 Small gerou vetores a partir do texto e o BERTopic agrupou as letras. Gênero, artista e ano ficaram fora das entradas do modelo. [Proposta e método de reprodução](PROPOSTA_PESQUISA.md)

## Grupos observados

O BERTopic agrupou 360 das 500 letras em cinco grupos. As 140 restantes (28%) ficaram sem atribuição. A leitura assistida examinou 45 letras, com três exemplos representativos e cinco sorteados para cada grupo, mais cinco sorteados entre as letras sem atribuição. A coluna de apoio conta, entre as cinco sorteadas, as letras em que o rótulo provisório descreve um assunto central.

| Grupo | Letras (% do piloto) | Rótulo provisório | Apoio nas sorteadas | Evidência e limite do rótulo |
| --- | ---: | --- | ---: | --- |
| 0 | 163 (32,6%) | Amor e relações afetivas | 5/5 | Há declarações de amor, separações, saudade e tentativas de reconciliação. É um grupo amplo e se sobrepõe ao grupo 4. |
| 1 | 86 (17,2%) | Tradições musicais e convivência | 3/5 | Parte das letras celebra samba, rodas, instrumentos e práticas coletivas. Uma letra retoma a história do forró. Entre os desvios há narrativas de abordagem policial e de ostentação. |
| 2 | 46 (9,2%) | Fé cristã e louvor | 4/5 | Oração, adoração e confiança em Deus aparecem de forma recorrente. Em um exemplo, a fé divide espaço com a convivência familiar e a aceitação das diferenças. |
| 3 | 40 (8,0%) | Dança, festa e refrões corporais | 3/5 | Há convites a dançar, comandos coreográficos e referências a bebida e movimento. Algumas letras compartilham a repetição e a linguagem corporal, com assuntos como paquera ou sexo. |
| 4 | 25 (5,0%) | Desilusão e saudade amorosa | 4/5 | Rompimentos e relações instáveis aparecem ligados a telefonemas, bloqueio no celular, bebida e saudade. Uma letra sorteada fala de skate e identidade urbana. |
| -1 | 140 (28,0%) | Sem atribuição | — | Entre cinco letras lidas há exemplos de amor, saudade e gratidão com referências à fé. A ausência de atribuição também ocorre em letras com temas reconhecíveis. |

O grupo 2 tem a interpretação mais específica nos exemplos. O grupo 0 cobre um assunto mais amplo. A sobreposição entre os grupos 0 e 4 e a variedade nos grupos 1 e 3 mostram por que o catálogo precisa incluir exemplos e limites junto de cada rótulo. As proporções descrevem o piloto. A leitura assistida serve de avaliação inicial e ainda pode ser conferida de forma independente.

## Efeito dos versos repetidos

Repetimos o BERTopic com as mesmas 500 letras e os mesmos parâmetros de agrupamento. Na segunda execução, cada verso idêntico ficou apenas na primeira posição em que ocorreu na letra. A alteração afetou 472 letras e retirou 10.755 ocorrências repetidas. Também ajustamos TF-IDF com NMF às mesmas 500 letras como referência lexical.

| Configuração | Grupos ou componentes | Letras sem grupo | Coerência média (NPMI) |
| --- | ---: | ---: | ---: |
| BERTopic com texto limpo | 5 | 140 (28,0%) | −0,350 |
| BERTopic com uma ocorrência por verso | 2 | 53 (10,6%) | −0,020 |
| TF-IDF com NMF | 12 | Pesos por componente | 0,008 |

O NPMI mede a associação entre termos. Usamos os cinco primeiros termos individuais de cada tópico e janelas de 20 tokens nas 1.750 letras reservadas da amostra de descoberta. A média dá o mesmo peso a cada tópico. Pares sem coocorrência recebem −1. O valor mais alto nesta comparação ficou perto de zero. O número de tópicos e a cobertura ajudam a interpretar o resultado junto da leitura dos exemplos. [Bouma, normalização do PMI](https://svn.spraakdata.gu.se/repos/gerlof/pub/www/Docs/npmi-pfd.pdf) · [Röder, Both e Hinneburg, coerência de tópicos](https://papers.dice-research.org/2015/WSDM_Palmetto/WSDM_palmetto_public.pdf)

Ao contar cada verso uma vez, a cobertura do BERTopic subiu de 72,0% para 89,4% e 402 letras (80,4% do piloto) ficaram no mesmo grupo. Os exemplos desse grupo incluem amor, memórias da vida e abordagens policiais. O agrupamento com vocabulário de fé voltou a aparecer, com 45 letras. As duas configurações mostram um equilíbrio entre a proporção de letras agrupadas e o detalhamento dos grupos. O catálogo usa a primeira configuração, que apresentou mais grupos para examinar.

Para reproduzir o teste a partir do piloto original:

```powershell
.\.tmp\venv_bertopic\Scripts\python.exe .\descobrir_topicos.py --por-periodo 100 --sem-repeticoes --saida resultados_topicos/descoberta/piloto_500_sem_repeticoes
.\.venv\Scripts\python.exe .\avaliar_coerencia_topicos.py
```

## Fechamento do trabalho

1. Conferir de forma independente as letras sorteadas, começando pelos grupos 1 e 3. São dez exemplos e concentram a maior dúvida de interpretação. Registrar os casos em que o rótulo cobre o tema central, cobre apenas parte da letra ou deixa o tema de fora.
2. Consolidar o texto de metodologia, resultados e limitações com o catálogo e a comparação entre configurações. A discussão pode usar o grupo 2 como exemplo de tópico claro e o grupo 1 como exemplo de agrupamento heterogêneo.
3. Se a versão final incluir uma pergunta sobre mudanças ao longo do tempo, usar os anos de catálogo como referência e calcular as proporções sobre o corpus principal. O piloto já fornece material para uma entrega com foco em descoberta e interpretação.
