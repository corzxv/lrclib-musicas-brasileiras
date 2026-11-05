# Resultado da seleção LRCLIB por título

A execução foi concluída. A contagem de registros no SQLite e a quantidade de
linhas de dados no CSV foram conferidas e coincidem com o resumo da execução.

| Medida | Quantidade |
| --- | ---: |
| Faixas percorridas em `tracks` | 33.714.178 |
| Faixas selecionadas pelo título | 434.156 (1,29% do total) |
| Faixas selecionadas com letra disponível, excluindo instrumentais | 419.040 (1,24% do total) |
| Selecionadas sem letra ou instrumentais | 15.116 |
| Títulos distintos selecionados, normalizados | 154.319 |
| Nomes de artistas distintos na seleção | 77.339 |

O intervalo entre os timestamps de início e fim no resumo foi de
9 minutos e 32 segundos.

## Método usado no projeto

Foram percorridos 33.714.178 registros de faixas do dump LRCLIB. A seleção foi
feita exclusivamente pelo título da música, utilizando o modelo de identificação
de idiomas fastText `lid.176.bin`. Foram retidas as faixas cujo idioma mais
provável do título foi português (`pt`), com score mínimo de 0,5. O procedimento
selecionou 434.156 faixas, das quais 419.040 possuíam letra disponível
e não estavam marcadas como instrumentais. As letras foram copiadas a partir
da versão mais recente indicada em `tracks.last_lyrics_id`, sem classificação
do conteúdo da letra.

O conjunto contém candidatas a músicas em português identificadas pelo título.
Não houve validação manual ou medição de precisão e cobertura. Títulos curtos,
nomes próprios e termos compartilhados entre idiomas podem gerar falsos
positivos e falsos negativos. O método não determina nacionalidade do artista.
Registros em álbuns e versões diferentes foram mantidos; títulos distintos
não equivalem a composições ou letras únicas.

## Consultar os arquivos

- `titulos_portugues.csv`: lista de faixas, artistas, IDs, scores e disponibilidade
  de letra; separador `;`, codificação UTF-8 com BOM.
- `resultados.sqlite3`: tabela `candidatas`, com metadados, letra em `letra`
  e versão sincronizada em `letra_sincronizada`.
- `resumo.json`: contadores, configuração e ponto final da execução.

Para obter somente as faixas com letra disponível no SQLite:

```sql
SELECT track_id, titulo, artista, letra, letra_sincronizada
FROM candidatas
WHERE tem_letra = 1;
```

Os dados já estão salvos no SQLite. A exportação opcional para JSONL compactado
pode ser feita com o comando abaixo, executado na pasta do projeto:

```powershell
.\.venv\Scripts\python.exe .\extrair_por_titulo.py --exportar
```
