# Dados abertos nas instituições federais de ensino: persistência e qualidade (2020–2026)

Código e resultados para reproduzir a auditoria de dados abertos das instituições federais de ensino
brasileiras (universidades, institutos federais, CEFETs e UTFPR) usada no artigo
*"Dez anos do Decreto 8.777/2016: conformidade formal e persistência dos dados abertos nas instituições
federais de ensino (2020–2026)"* (em avaliação).

A pergunta do estudo: dez anos após o Decreto 8.777/2016, em que medida as instituições federais de ensino
oferecem dados acadêmicos abertos **disponíveis, persistentes, atuais e interoperáveis**?

## Estrutura

```
src/
  descobrir_portais.py     # acha portais (CKAN e páginas HTML), cataloga recursos, gera alvos.json
  auditar_dados_abertos.py # acessa cada recurso e mede os indicadores
  gerar_resultados.py      # gera as tabelas do artigo a partir dos CSVs de uma rodada
dados/
  universo.csv             # instituições auditadas (sigla, nome, tipo, UF, domínio, portal conhecido)
  universo_modelo.csv      # modelo do formato
resultados/<data>/         # uma pasta por rodada de coleta
  auditoria_<data>.csv         # os 121 recursos usados no ETL de 2023
  auditoria_novas_<data>.csv   # recursos propostos pela descoberta
  descoberta/                  # resumo.csv, catalogo.csv, probes.csv, alvos.json
  tabelas_artigo.md            # tabelas usadas no manuscrito
  logs/
coletar.sh                 # roda uma rodada completa
```

## Como reproduzir

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./coletar.sh                      # cria resultados/<data de hoje>/
```

Para só regenerar as tabelas de uma rodada já coletada:

```bash
python src/gerar_resultados.py --auditoria resultados/2026-12-01/auditoria_2026-12-01.csv \
  --novas resultados/2026-12-01/auditoria_novas_2026-12-01.csv \
  --resumo resultados/2026-12-01/descoberta/resumo.csv --saida /tmp/tabelas.md
```

## Indicadores

| Dimensão | Medida |
|---|---|
| Existência de portal | `status_descoberta`: ckan, pagina_com_links, pagina_sem_links, nao_localizado |
| Acessibilidade / persistência | resultado do acesso (ok, códigos HTTP, sem conexão, erro de leitura) e certificado inválido |
| Volume | `total_registros` |
| Completude | `pct_celulas_vazias` em amostra de até 1.000 linhas |
| Atualidade | `criado` e `ultima_modificacao` (metadados CKAN ou cabeçalho HTTP) |
| Interoperabilidade | `cobertura_canonica`: fração dos campos mínimos de cada coleção reconhecidos pelos nomes de coluna |
| Qualidade técnica | formato, aproximado à escala de 5 estrelas de Berners-Lee |

Os scripts guardam apenas metadados e indicadores agregados. Nenhum registro individual
(nome de docente ou discente, por exemplo) é armazenado.

## Ondas comparadas

| Onda | Abrangência | Origem |
|---|---|---|
| 2020 | 45 instituições com portal; 25 integradas | protótipo DBacademic |
| 2023 | 108 instituições, 265 coleções; ETL com 64 instituições e 121 recursos | levantamento e pipeline do projeto DBacademic |
| 2026 | 114 instituições; 223 recursos auditados | este repositório |

A lista dos 121 recursos de 2023 está embutida em `src/auditar_dados_abertos.py`.

## Protocolo e limitações

- **Rodadas:** o protocolo prevê pelo menos três rodadas em dias distintos. Um recurso só é considerado
  indisponível se falhar em todas.
- **Rede de origem:** a rodada `2026-12-01` foi executada em infraestrutura de nuvem fora da rede brasileira,
  e vários servidores `.edu.br` recusaram as conexões. O resultado `erro_conexao` é tratado como
  **inconclusivo**. As rodadas definitivas devem ser feitas a partir de rede brasileira.
- **`nao_localizado`** significa que os métodos automáticos não acharam evidência, não que a instituição não
  publique dados. `probes.csv` registra cada URL testada.
- A classificação das coleções por palavras-chave (docentes, discentes, cursos...) é uma sugestão e precisa
  de validação humana por amostragem. Em especial, coleções de "discentes" podem ser tabelas agregadas.
- A cobertura canônica depende do dicionário de sinônimos em `auditar_dados_abertos.py`.
- Cada rodada é um retrato da data em que foi feita.

### Notas sobre a rodada 2026-12-01

- O IFRR foi auditado depois da rodada principal, com a correção da chave `data_type` na configuração
  (linha 304 de `auditar_dados_abertos.py`), e o resultado foi incorporado ao CSV.
- A chave `ufmt` da configuração herdada de 2023 aponta para a UFTM; a anotação sai marcada "[revisar]".

## Licença

A definir.
