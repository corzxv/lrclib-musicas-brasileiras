# Como o vocabulário das letras mudou de 2000 a 2023

A análise estima quais perfis de vocabulário ganham ou perdem peso nos anos cadastrados no Kaggle, dentro de cada gênero. Ela usa 17.239 grupos de música e artista. Sertanejo, samba e forró somam 14.205 grupos e formam o recorte da comparação temporal.

## Resultados para apresentar

| Gênero e perfil | 2000 a 2004 | 2020 a 2023 | Mudança com os mesmos artistas |
| --- | ---: | ---: | ---: |
| Sertanejo, T02: gente, cê, cama, boca, beijo | 5,4% | 20,5% | +6,3 p.p. em 17 artistas |
| Sertanejo, T01: amar, viver, paixão, olhar | 14,8% | 8,6% | −7,3 p.p. em 17 artistas |
| Samba, T07: samba, sambar, roda, carnaval | 11,9% | 14,1% | −0,8 p.p. em 32 artistas |
| Forró, T02: gente, cê, cama, boca, beijo | 9,0% | 17,0% | +4,9 p.p. em 7 artistas |

Os percentuais são pesos médios do modelo, com o mesmo peso para cada artista dentro da faixa. Uma letra pode contribuir para vários perfis. Na comparação pareada, cada artista precisa ter pelo menos três letras de cada lado no mesmo gênero.

No sertanejo, o perfil T02 ganhou peso nas cinco faixas. O aumento persistiu entre os 17 artistas em comum e ficou em +6,1 p.p. após retirar os registros com sinalização da auditoria da comparação pareada. No samba, o ganho de T07 na comparação geral se inverteu no grupo pareado. Essa diferença mostra a importância de explicitar quais artistas entram em cada período. No forró, a comparação pareada tem somente sete artistas e deve ser lida com cautela.

![Perfis de vocabulário nos três gêneros](temas_por_periodo.png)

## Como o experimento funciona

O texto é representado por TF-IDF de palavras e pares de palavras. A fatoração não negativa de matrizes (NMF) aprende 12 perfis nas 13.792 letras de treino e aplica os mesmos perfis a toda a base. Artista, gênero e ano são usados para formar as comparações depois do ajuste. O mapa mostra a média dos pesos normalizados nos cinco períodos. A última faixa tem quatro anos.

Os perfis descrevem palavras que aparecem juntas. Alguns são fáceis de interpretar, como o perfil de religiosidade com “deus”, “senhor”, “jesus” e “fé”. Outros são influenciados por frases recorrentes, como T05 e T10, e pedem leitura de exemplos antes de receber um rótulo semântico. A distribuição da base, a seleção de artistas, as datas de relançamentos e a escolha do número de tópicos limitam a interpretação. As diferenças são descritivas para esta amostra. Uma data de catálogo pode ser posterior ao contexto em que a letra foi escrita.

A rede MLP fica no notebook como experimento complementar. Ela testa se o vocabulário contém sinais capazes de prever a faixa, com 31,1% de acerto no teste anterior. A análise de tópicos serve para examinar quais perfis mudam.

[Exemplo oficial de extração de tópicos com NMF](https://scikit-learn.org/stable/auto_examples/applications/plot_topics_extraction_with_nmf_lda.html)

## Abrir no Colab

1. Abra [Google Colab](https://colab.research.google.com/) com sua conta Google. Use **Arquivo → Fazer upload de notebook** e escolha `Evolucao_das_letras_Colab.ipynb`.
2. Com o ambiente padrão de CPU, clique em **Executar tudo** e envie `resultados_contexto/dados_colab.zip` quando solicitado.
3. Abra `resultados_contexto/analise_temas.zip` no painel de arquivos do Colab para baixar as tabelas e a figura. Também dá para marcar `BAIXAR_RESULTADOS = True` na primeira célula.
4. Para repetir também a rede do piloto, marque `RODAR_REDE = True` na primeira célula e execute novamente.

O ambiente gratuito do Colab basta para esta análise em CPU. A disponibilidade de GPU é variável. [Perguntas frequentes do Colab](https://research.google.com/colaboratory/faq.html)

O notebook contém o código. O pacote de entrada contém as letras e é mantido localmente fora do Git. Os resultados agregados podem ser consultados neste relatório e no ZIP de análise.

Para recriar o notebook depois de mudar o código, execute `python gerar_notebook_colab.py` na raiz do projeto. Para recriar a entrada no PowerShell, com os conjuntos da etapa anterior disponíveis:

```powershell
New-Item -ItemType Directory -Force -Path resultados_contexto | Out-Null
Compress-Archive -LiteralPath resultados_treino/manifesto.csv,resultados_treino/treino.jsonl.gz,resultados_treino/validacao.jsonl.gz,resultados_treino/teste.jsonl.gz -DestinationPath resultados_contexto/dados_colab.zip -Force
```
