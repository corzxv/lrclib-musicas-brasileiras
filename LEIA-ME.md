# Extração simples do LRCLIB por título

O fluxo atualizado, que valida o idioma das letras no dump inteiro e aplica
referência de artistas brasileiros, está em [EXECUTAR_BASE_BR.md](EXECUTAR_BASE_BR.md).
Este arquivo descreve a primeira coleta por títulos, mantida para consulta.

O script seleciona faixas cujo **título** é classificado como português pelo
fastText `lid.176.bin`, com score de pelo menos `0.5`. Em seguida copia a letra
dessas faixas. **O conteúdo da letra não é classificado.** São candidatas a músicas
em português, não um conjunto com idioma das letras confirmado.

Títulos curtos, nomes próprios e palavras compartilhadas entre idiomas podem
causar erros. Aceitamos essa limitação para simplificar o projeto da matéria.
O método inclui português de qualquer país; não identifica nacionalidade.

## Executar no PowerShell

Nesta pasta:

```powershell
Set-Location 'C:\Users\Concursos Felipe\Documents\ChatGPT\Redes Neurais'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\extrair_por_titulo.py
```

O ambiente e a dependência já foram preparados durante a criação do projeto;
se ainda estiverem presentes, basta executar a última linha. Não precisa ativar
o ambiente virtual nem mudar a política de execução do PowerShell.
Na primeira execução o script baixa o modelo oficial (~126 MB); depois funciona
sem internet. Não chama a API do LRCLIB nem envia seus títulos a serviços externos.

O banco padrão é:
`D:\TCC_LRCLIB\lrclib-db-dump-20261012T090639Z.sqlite3`.

### Testar uma parte primeiro

```powershell
.\.venv\Scripts\python.exe .\extrair_por_titulo.py --limite 100000
```

Depois execute sem `--limite` para continuar do ponto salvo. O limite conta
**novas faixas nesta execução**, não o total acumulado. `Ctrl+C` interrompe;
repita o comando para retomar. Um lote interrompido é refeito automaticamente.
Evite abrir duas extrações simultâneas na mesma pasta de saída.

### Consultar

```powershell
.\.venv\Scripts\python.exe .\extrair_por_titulo.py --resumo
.\.venv\Scripts\python.exe .\extrair_por_titulo.py --consultar 'Chico Buarque'
.\.venv\Scripts\python.exe .\extrair_por_titulo.py --exportar
```

`--resumo` usa os contadores salvos, inclusive durante uma execução. O CSV é
atualizado quando o programa termina, chega ao limite ou recebe `Ctrl+C`.
`--exportar` somente exporta resultados existentes; não continua a extração.

## Arquivos em `resultados_titulos`

- `resultados.sqlite3`: tabela `candidatas`, com título, artista, álbum, IDs,
  score do título, letra original e letra sincronizada. Pode abrir no DB Browser
  for SQLite. A letra mais recente é obtida por `tracks.last_lyrics_id`.
- `titulos_portugues.csv`: lista de faixas selecionadas, sem os textos longos,
  em UTF-8 e com `;` como separador para facilitar consulta no Excel.
- `resumo.json`: faixas analisadas, selecionadas, com letra, títulos distintos,
  artistas distintos e estado da execução.
- `letras_candidatas.jsonl.gz`: criado apenas com `--exportar`; um objeto JSON
  por linha, compactado, somente para faixas com `tem_letra=1`.

As letras ficam salvas no SQLite mesmo sem executar a exportação. Reserve espaço
para a seleção: a quantidade final é desconhecida; a exportação ocupa espaço
adicional. Não copiamos o dump inteiro.

`faixas_analisadas` é uma contagem exata dos registros percorridos em `tracks`.
`titulos_selecionados` conta registros/faixas, inclusive repetições em álbuns
diferentes. `titulos_distintos_selecionados` agrupa títulos ignorando caixa e
espaçamento; não equivale ao número de composições únicas.
`letras_extraidas` exclui instrumentais e registros sem texto. Versões de letras
antigas não são percorridas. Letras iguais de faixas distintas são preservadas.
`inferencias_modelo` conta consultas ao classificador após um cache em memória;
não é a contagem global de títulos distintos. Scores não são garantia de acerto.

O progresso mostra IDs para localizar o ponto da varredura. Há lacunas nos IDs:
o maior ID não é a quantidade de músicas. O número final só aparece ao concluir
a varredura, quando `status` for `concluido`.

## Opções

```powershell
# Caminhos alternativos e lote menor, se necessário:
.\.venv\Scripts\python.exe .\extrair_por_titulo.py --banco 'D:\outro.sqlite3' --saida '.\resultados_alternativos' --lote 2000

# Aceitar mais títulos que o modelo já classificou como pt, com menor score:
.\.venv\Scripts\python.exe .\extrair_por_titulo.py --min-score 0.3 --saida '.\resultados_score03'
```

O score padrão é uma escolha prática, sem calibração neste dump. Diminuí-lo
aceita mais títulos com baixa confiança e pode aumentar falsos positivos.
Para mudar o banco, o modelo ou o score, use outra pasta de saída. A execução
reutiliza automaticamente resultados quando a configuração é a mesma.

## Como funciona

1. Lê somente os metadados de `tracks` em lotes de 5.000, por chave primária.
2. Normaliza caixa e espaços, preservando acentos, e classifica apenas o título
   (limitado a 512 caracteres). Reutiliza até 100.000 títulos recentes em cache.
3. Quando o idioma mais provável é `pt` e o score atinge o limite, busca a letra
   mais recente. Não lê letras das faixas descartadas.
4. Salva a seleção e o ponto de retomada juntos a cada lote. O dump original é
   aberto em modo somente leitura e imutável, adequado a um arquivo estático.

O script trabalha com memória limitada aos lotes, cache e modelo. Não há lista
de artistas, tradução, redes neurais grandes, treinamento ou varredura do texto
das letras. O tempo total depende principalmente do disco e dos títulos novos;
use uma execução limitada para observar a velocidade no seu computador.

## Fontes do método

- [fastText: identificação de 176 idiomas e download oficial do modelo](https://fasttext.cc/docs/en/language-identification.html)
- [fastText: classificação de listas de textos em Python](https://fasttext.cc/docs/en/python-module.html)
- [fasttext-community: versão Python utilizada, com suporte ao Windows/Python 3.13](https://pypi.org/project/fasttext-community/0.11.9/)

O modelo é distribuído sob CC BY-SA 3.0; veja a página oficial para atribuição e
referências. A classificação do título não demonstra o idioma da letra e isso
deve constar na descrição do método no trabalho.
