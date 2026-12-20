# Dados abertos nas instituições federais de ensino: diagnóstico dez anos após o Decreto 8.777/2016

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25453092.svg)](https://doi.org/10.5281/zenodo.25453092)

Código, dados e resultados que reproduzem o artigo (publicado na REMUNOM, [DOI 10.66104/n1rrqz66](https://doi.org/10.66104/n1rrqz66)) que diagnostica os dados abertos das
universidades e dos institutos federais brasileiros dez anos após o Decreto 8.777/2016.

**Pergunta:** qual é o estado dos dados abertos das instituições federais de ensino quanto a presença, volume,
escopo, formato, atualidade, metadados e qualidade das coleções acadêmicas?

O estudo combina duas fontes: os **portais próprios** das instituições (localizados e catalogados
automaticamente) e o **Portal Brasileiro de Dados Abertos** (dados.gov.br). As coleções acadêmicas (cursos,
docentes, discentes) encontradas nos portais próprios têm o conteúdo auditado. Nenhum registro individual é
armazenado: os scripts guardam só metadados e indicadores agregados.

## Estrutura

```
coletar.sh / coletar.py      rodada completa de coleta (bash / Python, inclusive Windows)
src/
  descobrir_portais.py       localiza portais próprios (CKAN e páginas) e cataloga conjuntos e recursos
  auditar_dados_abertos.py   acessa cada recurso e mede registros, completude e colunas
  coletar_dados_gov_br.py    organizações e conjuntos no dados.gov.br (token pessoal)
  diagnostico.py             indicadores do estado atual (tabelas do artigo)
  gerar_resultados.py        estabilidade dos recursos usados em 2023 (análise complementar)
  cobertura_canonica.py      cobertura do conjunto mínimo de atributos das coleções acadêmicas
  consolidar.py              junta rodadas de dias diferentes e mede a instabilidade entre elas
  numeros_artigo.py          números do artigo que combinam as duas fontes e a verificação manual
  material_suplementar.py    tabelas suplementares pedidas na avaliação (universo, manifesto, estratos, formatos...)
  figura_distribuicao.py     Figura 1 (distribuição por instituição de licença e atualidade)
  conferir_universo.py       confere o universo com o cadastro oficial do MEC (e-MEC)
  tarefas_validacao.py       amostra e avaliação da validação humana da classificação temática
  gerar_verificacao.py       planilha de verificação manual das instituições sem dados localizados
  planilha_verificacao.py    converte essa planilha entre CSV e Excel
dados/
  universo.csv               113 instituições (74 universidades, 39 institutos), com situação e portal conhecido
  orgs_dados_gov_br.csv      organização de cada instituição no dados.gov.br (revisada manualmente)
  mapa_colunas.csv           correspondência nome de coluna -> atributo canônico (revisável)
  verificacao_manual.csv     verificação manual das instituições sem dado aberto localizado
  criacao_instituicoes_recentes.csv   leis de criação das instituições recentes, com fonte
  validacao_gabarito.csv     classificação automática da amostra de validação (fora da planilha)
resultados/<rodada>/         uma pasta por rodada de coleta
resultados/conferencia_universo/   lista do e-MEC e conferência do universo
docs/                        guias e planilhas das tarefas manuais
```

## Instalação

```bash
python -m venv .venv
source .venv/bin/activate          # Windows (Git Bash): source .venv/Scripts/activate
pip install -r requirements.txt    # Windows (PowerShell): .venv\Scripts\activate
cp .env.exemplo .env               # e coloque no .env o token do dados.gov.br
```

O token do dados.gov.br é pessoal: entre em dados.gov.br com a conta gov.br e abra **Minha Conta**. O `.env`
está no `.gitignore` e nunca vai para o repositório. Sem token, a coleta funciona, mas pula o dados.gov.br.

## Reproduzir o artigo

### 1. Coletar (uma rodada por dia, em pelo menos três dias diferentes)

```bash
./coletar.sh                 # ou: python coletar.py   (grava em resultados/<data de hoje>/)
```

Rode a partir de uma **rede brasileira**: vários servidores `.edu.br` recusam acessos de fora do país. Para duas
rodadas no mesmo dia, use rótulos distintos (`./coletar.sh 2026-12-04-ufma`); a data é lida dos 10 primeiros
caracteres. Cada rodada registra versões, commit e horários em `ambiente.txt`.

### 2. Consolidar as rodadas

```bash
python src/consolidar.py --todas --saida-dir resultados/consolidado
```

Regras: o portal de cada instituição vale pelo melhor resultado entre as rodadas (CKAN > página com links >
página sem links > não localizado; no empate, a mais recente), e o catálogo vem dessa rodada; cada recurso vale
pelo resultado legível mais recente; no dados.gov.br vale a rodada mais recente com conjuntos abertos. Um portal
ou recurso só é indisponível se falhar em todas as rodadas. `instabilidade.md` resume o que mudou entre elas.

### 3. Indicadores complementares

```bash
python src/cobertura_canonica.py --rodada resultados/consolidado
python src/numeros_artigo.py --rodada resultados/consolidado --referencia 2026-12-03
python src/material_suplementar.py --rodada resultados/consolidado --referencia 2026-12-03
python src/figura_distribuicao.py --rodada resultados/consolidado --referencia 2026-12-03
python src/conferir_universo.py --arquivo resultados/conferencia_universo/PDA_Lista_Instituicoes_Ensino_Superior_do_Brasil_EMEC.csv
python src/tarefas_validacao.py avaliar      # depois de importar a planilha preenchida (ver abaixo)
```

### Onde está cada resultado do artigo

| No artigo | Arquivo gerado |
|---|---|
| Tabela 1 (presença) e seção 4.1 | `numeros_artigo.md` (com `dados/verificacao_manual.csv`) e `diagnostico.md`, seções 1 e 1b |
| Tabela 2 (validação humana) e seções 3.5 e 4.2 | `resultados/validacao_tematica.md`, `resultados/validacao_tematica_ref_Suelen.md` e `diagnostico.md`, seção 3b (grupos CKAN) |
| Tabela 3 (coleções) e seção 4.2 | `numeros_artigo.md` e `diagnostico.md`, seções 2, 3 e 3b |
| Tabela 4 (formatos) | `numeros_artigo.md` e `diagnostico.md`, seção 4 |
| Tabela 5 (atualidade) | `diagnostico.md`, seções 1b e 5 |
| Figura 1 (distribuição por instituição) | `figura_distribuicao.png` e `.csv` |
| Tabela 6 (metadados) | `numeros_artigo.md` e `diagnostico.md`, seção 6 |
| Tabela 7 (coleções auditadas) e seção 4.6 | `diagnostico.md`, seção 7, e `cobertura_canonica.md` |
| Seção 4.7 (estabilidade) | `tabelas_artigo.md` e `instabilidade.md` |
| Universo | `resultados/conferencia_universo/conferencia.md` |
| Material suplementar (S1–S9) | `suplementar/material_suplementar.md` e um CSV por tabela |

Todos os resultados derivados são regenerados pelos scripts a partir dos arquivos brutos de cada rodada
(`descoberta/`, `dados_gov_br/`, `auditoria_*.csv`).

## Universo

113 instituições federais de ensino: 74 universidades (incluindo a UTFPR e as criadas ou transformadas até 2026) e
39 institutos federais. O denominador são as **110 em funcionamento**; UNIND, UFESPORTE e UFFN estão marcadas como
`em_implantacao`. A lista coincide com as instituições federais ativas do cadastro e-MEC (baixado em 2026-12-02),
exceto o Colégio Pedro II, deixado de fora por ter a educação básica como atividade principal.

## Indicadores

| Dimensão | Medida |
|---|---|
| Presença | portal próprio com dados (CKAN ou página com links) e conjuntos abertos no dados.gov.br |
| Volume | conjuntos e recursos por instituição |
| Escopo | coleções acadêmicas por palavras-chave nos títulos; comparação com os grupos CKAN de cada portal |
| Formato | aberto e estruturado (CSV, JSON, ODS...), planilha proprietária (XLS/XLSX) ou não estruturado (PDF, TXT...) |
| Atualidade | última modificação do conjunto (CKAN) ou dos dados (dados.gov.br) |
| Metadados | licença, descrição e palavras-chave |
| Qualidade das coleções | registros, células vazias e cobertura do conjunto mínimo de atributos |
| Estabilidade | situação, em cada rodada, dos 121 recursos usados pelo projeto DBacademic em 2023 |

## Tarefas manuais

- **Verificação das instituições sem dado aberto localizado** (`docs/guia_verificacao_manual.*`,
  `docs/verificacao_manual.xlsx`): concluída; resultado em `dados/verificacao_manual.csv`. Portais encontrados
  são copiados para a coluna `portal_url` de `dados/universo.csv`, e a próxima rodada os testa primeiro.
- **Validação da classificação temática** (`docs/guia_tarefa_validacao.*`, `docs/tarefa_validacao.xlsx`): 100
  conjuntos sorteados (amostra estratificada, semente fixa), classificados sem acesso à classificação automática
  (guardada em `dados/validacao_gabarito.csv`). Dois avaliadores classificaram a amostra inteira, de forma
  independente; o primeiro (Andre, 94 conjuntos válidos) é a referência, e a segunda (Suelen) e uma terceira, que
  classificou parte da amostra (JLC), servem para medir a concordância entre avaliadores. Não houve reunião de
  consenso. Planilhas e o que mudou em `dados/planilhas_validacao/`; resultados em `resultados/validacao_tematica.md`
  e, com a Suelen como referência (análise de sensibilidade), em `resultados/validacao_tematica_ref_Suelen.md`.
  ```bash
  python src/tarefas_validacao.py importar --entrada dados/planilhas_validacao/tarefa_validacao_Andre.xlsx --avaliador Andre
  python src/tarefas_validacao.py importar --entrada dados/planilhas_validacao/tarefa_validacao_Suelen_normalizada.xlsx --avaliador Suelen
  python src/tarefas_validacao.py importar --entrada dados/planilhas_validacao/tarefa_validacao_JLC_parcial.xlsx --avaliador JLC
  python src/tarefas_validacao.py avaliar --referencia Andre
  python src/tarefas_validacao.py avaliar --referencia Suelen --saida resultados/validacao_tematica_ref_Suelen.md
  ```
  Sem `--referencia`, com dois avaliadores nas mesmas linhas, o `avaliar` usa as linhas em comum, grava as
  divergências em `dados/validacao_divergencias.xlsx` para uma reunião de consenso e passa a usar o consenso.
- **Revisão da correspondência de colunas** (opcional; não realizada para o artigo): preencha `campo_revisado` em `dados/mapa_colunas.csv` e
  rode de novo `cobertura_canonica.py`; as revisões têm prioridade sobre as regras.

## Limitações

- A disponibilidade varia de um dia para outro e até em poucas horas; por isso as rodadas em dias diferentes.
- Falhas de conexão e tempo esgotado são **inconclusivas**; servidor cujo nome não existe mais no DNS é
  `dominio_inexistente` (indisponível).
- `nao_localizado` significa que os métodos automáticos não encontraram o portal; as instituições nessa situação
  e sem conjuntos no dados.gov.br foram verificadas manualmente.
- A classificação temática por palavras-chave é uma aproximação, validada por amostragem (dois avaliadores com a
  amostra inteira, sem consenso) e pelos grupos CKAN; ela subestima o conteúdo acadêmico, sobretudo no dados.gov.br.
- A cobertura do conjunto mínimo de atributos depende das regras de correspondência e reconhece os atributos em todas as colunas
  (só a lista de colunas guardada se limita às 40 primeiras).

## Autores

- Suelen Melo de Sousa — UEMA — [0009-0003-3563-0416](https://orcid.org/0009-0003-3563-0416)
- Jessica Leocadio Costa — UFMA — [0009-0002-2403-1277](https://orcid.org/0009-0002-2403-1277)
- Bruno Dias Moraes — FACAM — [0009-0003-4269-5103](https://orcid.org/0009-0003-4269-5103)
- Paulo Tarcísio Lira de Sales — IPC — [0009-0004-4744-4693](https://orcid.org/0009-0004-4744-4693)
- André Moura Lima — UFMA — [0009-0001-7423-3021](https://orcid.org/0009-0001-7423-3021)
- Sérgio Souza Costa — UFMA — [0000-0002-0232-4549](https://orcid.org/0000-0002-0232-4549)

## Como citar

Artigo publicado:

> Sousa, Suelen Melo de; Costa, Jessica Leocadio; Moraes, Bruno Dias; Sales, Paulo Tarcísio Lira de; Lima, André Moura;
> Costa, Sérgio Souza. Dez anos do Decreto 8.777/2016: um diagnóstico dos dados abertos das instituições federais de
> ensino. *REMUNOM*, v. 13, n. 26, 2026. DOI: [10.66104/n1rrqz66](https://doi.org/10.66104/n1rrqz66).

Este repositório corresponde à versão **v1.0.1** (20/12/2026), arquivada no Zenodo:
[10.5281/zenodo.25453092](https://doi.org/10.5281/zenodo.25453092). Os metadados de citação estão em
[`CITATION.cff`](CITATION.cff) (o GitHub mostra o botão "Cite this repository").

## Licença

- **Código** (`.py`, `.sh`): MIT — ver [`LICENSE`](LICENSE).
- **Dados e resultados** (`dados/`, `resultados/`, `docs/`): CC BY 4.0 — ver [`LICENSE-DADOS.md`](LICENSE-DADOS.md).
  Dados de terceiros (cadastro e-MEC e metadados copiados dos portais) seguem os termos de quem os publicou.
