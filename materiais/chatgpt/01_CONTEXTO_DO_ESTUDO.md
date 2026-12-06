# Tópicos em letras brasileiras, 1970–2026

Este é o contexto de trabalho para um colega da disciplina de Redes Neurais da UnB. O projeto estuda quais assuntos aparecem nas letras brasileiras do acervo e como sua participação varia ao longo do tempo. Os números abaixo correspondem à versão de 120 slides.

## O que mudou na pesquisa

A ideia inicial era uma tarefa supervisionada com MLP. A orientação do professor deslocou a pergunta para descoberta e interpretação de grupos nas letras. A referência foi a dissertação *JuriDiscovery*, de Loreane Evelyn Nazareth Brandizzi, adaptada do domínio jurídico para letras de música. O estudo aproveita as letras já coletadas e usa gênero musical apenas como contexto opcional. O notebook da base datada documenta uma rodada anterior usada na auditoria.

## Base e unidade de análise

- 34.528 registros, 29.376 textos distintos e 1.064 artistas.
- A unidade de contagem é o par artista e título-base. Versões com a mesma letra podem aparecer em pares diferentes.
- As letras vieram do LRCLIB. As datas usadas são anos de catálogo oriundos do MusicBrainz em 21.359 registros e do Kaggle em 13.169.
- O corte vai de 1970 a 2026. Os volumes das seis faixas foram 3.138, 3.604, 4.736, 9.343, 9.121 e 4.586. A última faixa cobre sete anos.
- As curvas descrevem o acervo. O ano de catálogo pode corresponder a um lançamento ou a uma regravação e o corpus não tem pesos de escuta ou de população.

## Como foi feita a análise

O encoder multilíngue E5 pré-treinado gera vetores de 384 dimensões a partir do texto. UMAP reduz os vetores a cinco dimensões. HDBSCAN identifica agrupamentos por densidade e atribui `-1` aos pontos sem associação estável. c-TF-IDF e a leitura de exemplos ajudam a interpretar os nomes. Ano, artista e gênero ficaram fora das entradas do agrupamento.

A rodada **integral revisada** tem seis grupos, 12.331 registros no ruído (35,71%) e 80 em revisão de transcrição. A revisão aceitou 41 reatribuições do ruído para Fé e louvor após leitura. O grupo afetivo amplo é misto. Ele contém, por exemplo, *Sozinho*, na voz de Caetano Veloso, e *Construção*, de Chico Buarque.

O **ensaio com até cinco versos distintos** usa os mesmos registros e produz dez grupos. Há 27.246 registros no ruído (78,91%). Os grupos menores ajudam a explorar vocabulários específicos. A interpretação dos pontos usa uma projeção UMAP separada de duas dimensões, com amostragem por grupo. O tamanho aparente de um grupo no mapa depende dessa amostra.

Cada proporção por faixa divide a contagem do grupo por todos os registros daquela faixa, inclusive o ruído. O atlas também mostra taxas anuais e uma janela móvel de cinco anos que soma numeradores e denominadores. Os testes por fonte do ano e por texto distinto mantêm as atribuições dos agrupamentos.

## Principais achados

| Comparação | Resultado |
| --- | --- |
| Dança e festa | 0,99% a 3,90% no ensaio, entre 1970–1979 e 2020–2026. São 31 de 3.138 registros e 179 de 4.586. |
| Água e paisagens | 3,98% a 0,92% no ensaio. São 125 de 3.138 e 42 de 4.586. |
| Conferências dessas duas direções | A direção se preserva usando só datas do MusicBrainz, contando textos distintos em cada faixa e comparando 1970–1976 com 2020–2026. |
| Fé e louvor na rodada integral | 4,53% a 6,08% na base consolidada. Entre os registros com ano do MusicBrainz, 4,53% a 1,27%. |
| Sinalizações de conteúdo sexual | 0,57% a 2,94% na base consolidada e 0,57% a 1,49% usando MusicBrainz. Uma leitura amostral conferiu o contexto de 60 casos nos três assuntos investigados. |
| Criminalidade e violência | A cobertura lexical é parcial e a evolução temática ficou inconclusiva. A busca de violência, por exemplo, deixou passar *Mulheres de Atenas*. |

Os dados externos de escuta e mercado, população, religião e homicídios dão contexto para a discussão. Cada fonte mede um fenômeno diferente. A interpretação das letras continua restrita ao acervo e às atribuições do estudo.

## Como localizar as evidências

| Arquivo do Projeto do ChatGPT | Conteúdo |
| --- | --- |
| `01_CONTEXTO_DO_ESTUDO.md` | Esta síntese, com a evolução da pesquisa e a interpretação dos resultados. |
| `02_CODIGO_PARA_CONSULTA.md` | Código dos scripts principais de modelagem, revisão do ruído, triagem, gráficos e slides. |
| `03_RESULTADOS_DOS_SLIDES.json` | Tópicos, séries anuais e por faixa, denominadores, mapas, transição entre modelos, ocorrências lexicais e leitura de amostra. |
| `04_RELATORIO_METODOLOGICO.pdf` | Revisão do método, preparações comparadas e resultados. |

No JSON, `rodadas.integral` e `rodadas.exploratorio` são as duas análises. Em cada grupo, `serie` tem ano inicial da faixa, percentual, registros no grupo e total da faixa. `bases` traz os controles de fonte e de textos distintos. `anual` e `movel` são frações, com os anos na chave `anos`. `triagem.series` usa listas de ano inicial, registros sinalizados e total da faixa.

## Reproduzir o trabalho

**Gráficos e resultados da apresentação.** Extraia `estudo_letras_1970_2026.zip` e abra o `README.md`. O painel HTML e os GIFs já abrem. O comando abaixo recria em Python os gráficos e os GIFs a partir dos CSVs, sem consultar serviços externos nem precisar das letras. Na pasta extraída `estudo_letras_1970_2026`:

```text
python -m pip install -r requirements-visuais.txt
python scripts_visuais/gerar_exploracao_visual.py
```

**Rodar a modelagem a partir das letras.** Extraia `insumos_privados_modelagem_1970_2026.zip` na mesma pasta `estudo_letras_1970_2026`, mesclando as pastas. Esse segundo arquivo contém somente o recorte necessário e os metadados que o carregador consulta. Use o ambiente e os passos em `LEIA-ME-INSUMOS.md`, incluído no arquivo de insumos. As atribuições, as decisões de leitura e os valores usados na apresentação estão preservados no ZIP do estudo para conferência.

**Apresentação editável.** Peça ao responsável o acesso à apresentação de 120 slides ou seu arquivo PowerPoint. O módulo JavaScript registra a construção de gráficos e textos no ambiente de autoria. O painel HTML e os visuais do ZIP podem ser reutilizados de forma independente.

Em uma reprodução em pasta limpa, as atribuições integrais, a triagem e as séries dos slides bateram com a referência. A nova preparação do JSON variou somente na escolha dos pontos cinza de fundo dos mapas. Para repetir os visuais da apresentação, use o JSON e os arquivos de mapa que acompanham o estudo.

## Perguntas para começar

- “Explique de onde vieram os 34.528 registros e por que o ruído tem tamanhos diferentes nas duas rodadas.”
- “Mostre os numeradores e denominadores de Dança e festa e Água e paisagens em cada faixa. Refaça o gráfico a partir de `03_RESULTADOS_DOS_SLIDES.json`.”
- “Me guie para reproduzir os gráficos a partir da pasta extraída. Depois explique o que mais eu preciso para repetir a modelagem.”
