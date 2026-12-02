# Dados abertos nas instituições federais de ensino: persistência e qualidade (2020–2026)

Código e resultados para reproduzir a auditoria de dados abertos das instituições federais de ensino
brasileiras (universidades, institutos federais, CEFETs e UTFPR) usada no artigo
um artigo (em avaliação) que faz um diagnóstico dos dados abertos dessas instituições dez anos após o
Decreto 8.777/2016.

A pergunta do estudo: dez anos após o Decreto 8.777/2016, qual é o estado dos dados abertos das instituições
federais de ensino, em termos de presença, volume, escopo, formato, atualidade, metadados e qualidade das
coleções acadêmicas?

## Estrutura

```
src/
  descobrir_portais.py     # acha portais (CKAN e páginas HTML), cataloga recursos, gera alvos.json
  auditar_dados_abertos.py # acessa cada recurso e mede os indicadores
  diagnostico.py           # indicadores do estado atual (tabelas do artigo + CSV por instituição)
  gerar_resultados.py      # tabelas de persistência dos recursos de 2023 (análise complementar)
dados/
  universo.csv             # 113 instituições (74 universidades, 39 IFs): sigla, nome, tipo, UF,
                           # situacao (em_funcionamento / em_implantacao), domínio, portal conhecido
  universo_modelo.csv      # modelo do formato
resultados/<data>/         # uma pasta por rodada de coleta
  auditoria_<data>.csv         # os 121 recursos usados no ETL de 2023
  auditoria_novas_<data>.csv   # recursos propostos pela descoberta
  descoberta/                  # resumo.csv, catalogo.csv, probes.csv, alvos.json
  diagnostico.md               # tabelas do diagnóstico usadas no manuscrito
  diagnostico_instituicoes.csv # indicadores por instituição
  tabelas_artigo.md            # tabelas de persistência (complementar)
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
python src/diagnostico.py --rodada resultados/2026-12-01 --saida /tmp/diagnostico --referencia 2026-12-01
python src/gerar_resultados.py --auditoria resultados/2026-12-01/auditoria_2026-12-01.csv \
  --novas resultados/2026-12-01/auditoria_novas_2026-12-01.csv \
  --resumo resultados/2026-12-01/descoberta/resumo.csv --saida /tmp/tabelas.md
```

### No Windows

O `coletar.py` faz o mesmo que o `coletar.sh` e funciona no Windows (e no Linux e macOS). No PowerShell:

```powershell
git clone https://github.com/LambdaGeo/paper-opendata-uni.git
cd paper-opendata-uni
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.exemplo .env        # e edite o .env no Bloco de Notas, colocando o token do dados.gov.br
python coletar.py
```

No **Git Bash** também funciona o `coletar.sh`; a ativação do ambiente é `source .venv/Scripts/activate`.

Requisitos: Python 3.10 ou mais recente (no instalador, marque "Add python.exe to PATH") e Git. Se o PowerShell
recusar o `activate`, rode antes `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Duas máquinas no mesmo dia** gravariam na mesma pasta `resultados/<data>`. Nesse caso, use um rótulo em cada uma,
por exemplo `python coletar.py 2026-12-04-win` e `python coletar.py 2026-12-04-ufma`; a data de referência é
lida dos 10 primeiros caracteres do rótulo, e o `consolidar.py` trata as duas como rodadas separadas.

## Indicadores

| Dimensão | Medida |
|---|---|
| Existência de portal | `status_descoberta`: ckan, pagina_com_links, pagina_sem_links, nao_localizado |
| Volume e escopo | conjuntos e recursos por instituição; coleções acadêmicas por palavras-chave |
| Metadados | licença, descrição e palavras-chave de cada conjunto (portais CKAN) |
| Acessibilidade / persistência | resultado do acesso (ok, códigos HTTP, sem conexão, erro de leitura) e certificado inválido |
| Volume | `total_registros` |
| Completude | `pct_celulas_vazias` em amostra de até 1.000 linhas |
| Atualidade | `criado` e `ultima_modificacao` (metadados CKAN ou cabeçalho HTTP) |
| Interoperabilidade | `cobertura_canonica`: fração dos campos mínimos de cada coleção reconhecidos pelos nomes de coluna |
| Formato | aberto e estruturado (CSV, JSON, ODS...), planilha proprietária (XLS/XLSX) ou não estruturado (PDF, DOC, TXT...) |

Os scripts guardam apenas metadados e indicadores agregados. Nenhum registro individual
(nome de docente ou discente, por exemplo) é armazenado.

## Universo

113 instituições federais de ensino (74 universidades, incluindo a UTFPR e as criadas ou transformadas até
2026, e 39 institutos federais). Os indicadores usam como denominador as 110 em funcionamento; UNIND,
UFESPORTE e UFFN estão marcadas como `em_implantacao`.

Como análise complementar, `auditar_dados_abertos.py` traz embutidos os 121 recursos de 64 instituições usados
pelo projeto DBacademic em 2023, o que permite verificar quantos continuam acessíveis.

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

## Consolidação das rodadas

O protocolo prevê pelo menos três rodadas em dias diferentes. `src/consolidar.py` junta as rodadas numa
rodada consolidada, com a mesma estrutura de pastas, e roda o diagnóstico sobre ela:

```bash
python src/consolidar.py --todas --saida-dir resultados/consolidado
```

Regras: o portal de cada instituição vale pelo melhor resultado entre as rodadas (CKAN > página com links >
página sem links > não localizado; no empate, a mais recente), e o catálogo vem dessa rodada; cada recurso
auditado vale pelo resultado legível mais recente, ou pelo mais recente se nenhuma rodada o leu; no dados.gov.br
vale a rodada mais recente com conjuntos abertos. Um portal ou recurso só é indisponível se falhar em todas as
rodadas. `instabilidade.md`, `instabilidade_portais.csv` e `instabilidade_recursos.csv` registram o que mudou
entre as rodadas.

## Verificação manual

Roteiro para quem for fazer a verificação: `docs/guia_verificacao_manual.docx` (também em
[`.md`](docs/guia_verificacao_manual.md)), com a planilha `docs/verificacao_manual.xlsx` (listas suspensas,
células a preencher em amarelo). `src/planilha_verificacao.py` gera a planilha a partir dos CSV e importa de volta
a planilha preenchida.

`dados/verificacao_manual.csv` lista as instituições em funcionamento sem nenhum conjunto aberto localizado,
nem em portal próprio nem no dados.gov.br, com o que a coleta já encontrou sobre cada uma. A planilha é gerada
a partir de uma rodada:

```bash
python src/gerar_verificacao.py --rodada resultados/2026-12-01 --saida dados/verificacao_manual.csv
```

Para cada instituição, buscar no site institucional e na organização correspondente do dados.gov.br, e
preencher:

| Coluna | Valores |
|---|---|
| `tem_portal_proprio` | `sim` / `nao` |
| `url_portal` | endereço do portal ou da página de dados abertos |
| `publica_no_dados_gov_br` | `sim` / `nao` / `so_catalogado` (conjuntos cadastrados, nenhum aberto) |
| `tem_cursos`, `tem_docentes`, `tem_discentes` | `sim` / `nao` / `agregado` (só totais, sem registros individuais) |
| `observacao`, `verificado_por`, `data_verificacao` | texto livre, iniciais, AAAA-MM-DD |

Se encontrar um portal, copie a URL para a coluna `portal_url` de `dados/universo.csv`: na próxima rodada a
descoberta testa primeiro o endereço informado.

## Cobertura de campos canônicos

`src/cobertura_canonica.py` recalcula a cobertura das coleções de cursos, docentes e discentes a partir dos nomes de
coluna já auditados, com um conjunto mínimo de atributos por coleção (regras em `SCHEMA`). A correspondência nome a
nome fica em `dados/mapa_colunas.csv`: para revisá-la, preencha `campo_revisado` (o campo correto, ou `-` se a coluna
não corresponde a nenhum) e rode de novo; as revisões têm prioridade sobre as regras e são preservadas.

```bash
python src/cobertura_canonica.py --rodada resultados/2026-12-01-r2   # grava cobertura_canonica.md na rodada
```

## Validação da classificação e do universo (tarefas C e G)

`docs/tarefas_C_G.xlsx` e `docs/guia_tarefas_C_G.docx` (também em [`.md`](docs/guia_tarefas_C_G.md)): a tarefa C
classifica à mão uma amostra estratificada de 100 conjuntos (semente fixa) para medir a precisão da classificação
por palavras-chave; a tarefa G confere as 113 instituições na lista oficial. A classificação automática da amostra
fica em `dados/validacao_gabarito.csv`, fora da planilha, para não influenciar quem classifica: envie ao aluno só a
planilha e o guia.

```bash
python src/tarefas_validacao.py importar --entrada tarefas_C_G_ABC.xlsx
python src/tarefas_validacao.py avaliar      # resultados/validacao_tematica.md
```

## Portal Brasileiro de Dados Abertos (dados.gov.br)

Instituições sem portal próprio podem publicar só no dados.gov.br. A API do portal exige uma chave pessoal:
entre em dados.gov.br com a conta gov.br, abra **Minha Conta** e copie a chave da API. Passe-a por variável de
ambiente (nunca grave a chave em arquivo do repositório):

O mais simples é guardar o token num arquivo `.env` na raiz do repositório (ele está no `.gitignore` e nunca
vai para o GitHub):

```bash
cp .env.exemplo .env      # e edite o .env colocando o token
```

O `coletar.sh` e o `coletar_dados_gov_br.py` leem o `.env` automaticamente. Também funciona por variável de
ambiente:

```bash
export DADOS_GOV_BR_CHAVE='sua-chave'
python src/coletar_dados_gov_br.py --universo dados/universo.csv --saida-dir resultados/<data>/dados_gov_br
```

Com a variável definida, o `coletar.sh` inclui essa etapa automaticamente, e o `diagnostico.py` cruza
portal próprio com dados.gov.br. A organização de cada instituição no portal está em
`dados/orgs_dados_gov_br.csv`, revisada manualmente (hospitais da EBSERH e nomes antigos, como CEFET-MG para a
UFCI-MG, enganam a correspondência automática). Instituições novas no universo precisam ser acrescentadas ali.

## Planos de Dados Abertos (painel da CGU)

O Painel de Monitoramento de Dados Abertos da CGU (centralpaineis.cgu.gov.br/visualizar/dadosabertos) não
oferece exportação aberta. A situação do PDA de cada instituição é registrada manualmente em
`dados/pda_cgu.csv`: `situacao_pda` (publicado, vencido, em elaboração, sem PDA), `vigencia_pda`, `url_pda`,
`data_consulta` (AAAA-MM-DD) e `observacao`.
