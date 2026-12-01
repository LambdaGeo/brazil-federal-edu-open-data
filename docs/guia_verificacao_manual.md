# Guia da verificação manual

Este guia explica as duas tarefas manuais do projeto. Elas completam a coleta automática, que não consegue
responder tudo sozinha.

As duas tarefas estão na planilha **verificacao_manual.xlsx**, uma em cada aba:

| Tarefa | Aba da planilha | Linhas | Tempo estimado |
|---|---|---|---|
| A. Conferir as instituições sem dado aberto localizado | A - Sem dado aberto | 14 | 2 a 3 horas |
| B. Registrar a situação do Plano de Dados Abertos (PDA) | B - PDA | 110 | 3 a 4 horas |

## Antes de começar

- Abra a planilha no Excel (ou LibreOffice Calc). A primeira aba, **Instruções**, resume este guia e traz uma
  linha de exemplo preenchida.
- Preencha **só as células amarelas**. As cinza já vêm preenchidas pela coleta automática: não altere, não
  apague colunas nem mude a ordem das linhas.
- Nas colunas com **seta**, escolha o valor na lista. O Excel recusa valores fora da lista.
- Datas no formato **AAAA-MM-DD** (por exemplo, 2026-12-03). Em `verificado_por`, use suas iniciais.
- Anote sempre o endereço (URL) do que encontrar. O que não tiver endereço não pode ser conferido depois.
- Faça cada tarefa de uma vez, na mesma semana, porque os sites mudam.

---

## Tarefa A — Instituições sem dado aberto localizado

A coleta automática não encontrou nenhum conjunto de dados aberto dessas 14 instituições, nem em portal
próprio nem no Portal Brasileiro de Dados Abertos (dados.gov.br). O objetivo é confirmar se isso é verdade ou se
a busca automática deixou passar algo.

Cada linha já traz o que a coleta encontrou:

- `portal_proprio_automatico`: `nao_localizado` (nada encontrado) ou `pagina_sem_links` (achou uma página sobre
  dados abertos, mas sem links para arquivos de dados);
- `url_encontrada_automaticamente`: a página encontrada, quando houver;
- `organizacao_dados_gov_br`: nome da instituição no dados.gov.br;
- `conjuntos_abertos_dados_gov_br` e `conjuntos_nao_abertos_dados_gov_br`: quantos conjuntos ela tem lá.

### Passo a passo para cada instituição

1. **Site da instituição.** Procure, nesta ordem:
   - o menu **Acesso à Informação** → **Dados Abertos** (é o padrão dos sites federais gov.br);
   - o rodapé do site;
   - uma busca no Google: `site:dominio.edu.br "dados abertos"` (troque pelo domínio da coluna `dominio`);
   - endereços comuns: `dados.<dominio>`, `dadosabertos.<dominio>`.
2. **Decida se há portal próprio com dados.** Só conta como `sim` se houver **arquivos de dados para baixar**
   (CSV, XLS, ODS, JSON) ou um catálogo de conjuntos. **Não contam:**
   - página que só tem o PDA (o plano) em PDF;
   - Portal da Transparência ou painéis de gráficos (Power BI, Qlik) sem opção de baixar os dados;
   - relatórios em PDF.
   Se o portal existir mas estiver fora do ar, tente em outro dia e registre em `observacao`.
3. **dados.gov.br.** Abra https://dados.gov.br/dados/organizacoes, procure a instituição e veja os conjuntos.
   - `sim`: há conjuntos com arquivos que podem ser baixados;
   - `so_catalogado`: há conjuntos cadastrados, mas sem arquivo aberto (só descrição, ou "previsão de abertura");
   - `nao`: nenhum conjunto.
4. **Coleções acadêmicas** (`tem_cursos`, `tem_docentes`, `tem_discentes`), olhando portal próprio e dados.gov.br:
   - `sim`: lista com um registro por curso, docente ou estudante;
   - `agregado`: só totais (por exemplo, "número de alunos por curso");
   - `nao`: não encontrado.
   Atenção: listas de **servidores** misturam docentes e técnicos. Só marque docentes como `sim` se a lista
   permitir separar os docentes (por exemplo, uma coluna de cargo).
5. **Registre** em `observacao` o que for útil, por exemplo: "PDA 2024–2026 publicado, sem dados", "portal fora do
   ar em 03/12 e 05/12", "dados só em PDF". Preencha `verificado_por` (suas iniciais) e `data_verificacao`
   (AAAA-MM-DD).
6. **Se encontrar um portal próprio**, deixe a URL na coluna `url_portal`. Ela será usada na próxima coleta
   automática.

### Exemplo de linha preenchida

| Coluna | Valor |
|---|---|
| sigla | UFXX |
| tem_portal_proprio | nao |
| url_portal | (vazio) |
| publica_no_dados_gov_br | so_catalogado |
| tem_cursos / tem_docentes / tem_discentes | nao / nao / nao |
| observacao | PDA 2025–2027 publicado em ufxx.edu.br/pda; 12 conjuntos no dados.gov.br sem arquivo |
| verificado_por | ABC |
| data_verificacao | 2026-12-03 |

---|---|---|---|---|---|---|---|
| UFXX | nao | | so_catalogado | nao | nao | nao | PDA 2025–2027 publicado em ufxx.edu.br/pda; 12 conjuntos no dados.gov.br sem arquivo |

---

## Tarefa B — Situação do Plano de Dados Abertos (PDA)

O PDA é o documento que cada instituição federal deve publicar, dizendo quais dados vai abrir e quando. A CGU
acompanha isso no Painel de Monitoramento de Dados Abertos. O painel não permite baixar os dados, por isso a
situação de cada instituição é anotada à mão.

1. Abra o painel: https://centralpaineis.cgu.gov.br/visualizar/dadosabertos
2. Para cada instituição da aba **B - PDA**, localize-a no painel e preencha:
   - `situacao_pda`: use exatamente um destes valores: `publicado`, `vencido`, `em_elaboracao`, `sem_pda`.
     Use a classificação que o próprio painel mostra;
   - `vigencia_pda`: o período do plano, por exemplo `2024-2026`;
   - `url_pda`: o endereço do PDA no site da instituição (procure em Acesso à Informação → Dados Abertos);
   - `data_consulta`: a data em que consultou (AAAA-MM-DD);
   - `observacao`: qualquer divergência, por exemplo "painel diz vencido, mas o site tem PDA 2025–2027".
3. **Dica:** o painel é atualizado nos primeiros 15 dias de cada mês e mostra a situação do mês anterior.
   Anote em `observacao` da primeira linha o mês de referência que o painel exibe.
4. Se uma instituição não aparecer no painel, escolha `nao_consta_no_painel` em `situacao_pda` e procure o PDA
   no site dela.

---

## Ao terminar

Salve a planilha no mesmo formato (.xlsx), com seu nome no arquivo (por exemplo,
`verificacao_manual_ABC.xlsx`), e envie para o professor.

Em caso de dúvida em algum caso, não force uma classificação: preencha o que tiver certeza e explique em
`observacao`. Casos duvidosos registrados valem mais que classificações erradas.

---

*Para o responsável pelo repositório:* a planilha é gerada e lida por `src/planilha_verificacao.py`.

```bash
python src/planilha_verificacao.py exportar --saida docs/verificacao_manual.xlsx
python src/planilha_verificacao.py importar --entrada verificacao_manual_ABC.xlsx
```

O `importar` confere as colunas e os valores das listas antes de regravar `dados/verificacao_manual.csv` e
`dados/pda_cgu.csv`. Copie as URLs de portal encontradas para a coluna `portal_url` de `dados/universo.csv`.
