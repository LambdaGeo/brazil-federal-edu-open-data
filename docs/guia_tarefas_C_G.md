# Guia das tarefas C e G

Estas duas tarefas conferem, à mão, dois pontos em que a coleta automática pode errar. Os resultados entram no
artigo como validação do método.

| Tarefa | Aba da planilha `tarefas_C_G.xlsx` | Linhas | Tempo estimado |
|---|---|---|---|
| C. Validar a classificação temática dos conjuntos de dados | C - Classificação | 100 | 4 a 5 horas |
| G. Conferir a lista oficial de instituições | G - Instituições | 113 | 2 a 3 horas |

## Antes de começar

- Abra a planilha no Excel (ou LibreOffice Calc). A primeira aba, **Instruções**, resume este guia e traz uma
  linha de exemplo.
- Preencha **só as células amarelas**. As cinza já vêm preenchidas: não altere, não apague colunas nem mude a
  ordem das linhas.
- Nas colunas com **seta**, escolha o valor na lista; o Excel recusa outros valores.
- Datas no formato **AAAA-MM-DD** (por exemplo, 2026-12-05). Em `verificado_por`, use suas iniciais.
- Na dúvida, **não force**: escolha a opção mais próxima e explique em `observacao`.

---

## Tarefa C — Validar a classificação temática

### Para que serve

O script classificou automaticamente milhares de conjuntos de dados, pelo título, em coleções acadêmicas (cursos,
docentes, discentes etc.). Essa classificação é rápida, mas erra: pode chamar de "cursos" uma ata de conselho que
cita cursos, ou deixar passar um conjunto acadêmico com título incomum. A sua classificação, feita com calma, serve
de referência para medir esses erros.

### Regra mais importante: classifique sem consultar a classificação automática

A planilha **não mostra** como o script classificou cada conjunto, de propósito. Não procure essa informação no
repositório, nos resultados ou com colegas. Se você souber a resposta automática, a validação perde o valor.

### Passo a passo para cada linha

1. Clique no **link**. Ele abre a página do conjunto, no portal da instituição ou no dados.gov.br.
2. Preencha **link_abre**: `sim` ou `nao`. Se não abrir, tente de novo mais tarde. Se continuar sem abrir,
   marque `nao`, preencha só `observacao`, `verificado_por` e `data_verificacao`, e passe para a próxima.
3. Leia o título, a descrição e, se ainda tiver dúvida, os nomes dos arquivos ou as primeiras linhas de um deles.
4. Escolha a **categoria_principal**, isto é, o assunto principal do conjunto. A mesma tabela está na aba
   **Categorias** da planilha, e ao clicar na célula aparece um lembrete:

   | Valor | Use quando o conjunto trata de… | Exemplos |
   |---|---|---|
   | `cursos` | cursos oferecidos | cursos de graduação, cursos técnicos, matriz curricular |
   | `docentes_professores` | professores | docentes ativos, titulação dos professores |
   | `discentes_estudantes` | estudantes | alunos matriculados, ingressantes, egressos |
   | `projetos_pesquisa_extensao` | projetos de pesquisa, extensão ou iniciação científica | projetos de extensão, bolsistas de IC |
   | `grupos_pesquisa` | grupos de pesquisa | grupos certificados no CNPq |
   | `tcc_dissertacoes_teses` | trabalhos acadêmicos de conclusão | TCCs, monografias, dissertações, teses |
   | `unidades_academicas` | unidades acadêmicas | departamentos, centros, campi |
   | `outra_academica` | outro tema de ensino ou pesquisa | turmas, estágios, processo seletivo, editais de IC |
   | `nao_academica` | gestão e assuntos administrativos | contratos, orçamento, diárias, patrimônio, atas de conselho |

5. **categoria_secundaria**: preencha só se o conjunto tratar claramente de um segundo assunto (por exemplo,
   "docentes e técnicos por campus" → principal `docentes_professores`, secundária `unidades_academicas`). Na maioria dos casos, deixe
   em branco.
6. **granularidade**:
   - `individual`: uma linha por pessoa, curso ou projeto (por exemplo, uma lista de docentes com nome);
   - `agregado`: só totais (por exemplo, "número de alunos por curso");
   - `nao_se_aplica`: para conjuntos não acadêmicos ou quando não há tabela.
7. Preencha **observacao** com o que ajudar a entender a decisão, e depois `verificado_por` e `data_verificacao`.

### Casos difíceis

- **Atas e resoluções de conselhos** (CONSEPE, CONSUNI, Conselho Diretor): `nao_academica`, mesmo que falem de
  cursos ou de ensino. O conjunto é sobre o funcionamento do conselho.
- **Listas de servidores**: se a lista permite separar os professores (por exemplo, tem uma coluna de cargo com
  "professor"), use `docentes_professores` e anote "inclui técnicos" em `observacao`. Se for só de técnicos-administrativos ou
  não permitir separar, use `nao_academica`.
- **Assistência estudantil, bolsas e auxílios para estudantes**: `outra_academica`.
- **Dados sobre a própria gestão acadêmica** (por exemplo, "relatório de gestão da pró-reitoria de graduação"):
  `nao_academica`, porque é sobre a gestão, e não sobre cursos ou estudantes.
- **Não decida pelo grupo ou pela unidade que publicou**: um conjunto publicado pela pró-reitoria de ensino pode
  ser um contrato; decida pelo conteúdo.

### Exemplo

| Coluna | Valor |
|---|---|
| link_abre | sim |
| categoria_principal | docentes_professores |
| categoria_secundaria | (vazio) |
| granularidade | individual |
| observacao | lista com nome, SIAPE, lotação e titulação |
| verificado_por / data_verificacao | ABC / 2026-12-05 |

---

## Tarefa G — Conferir a lista oficial de instituições

### Para que serve

As 113 instituições da aba G são o universo do estudo: todos os percentuais do artigo são calculados sobre elas.
É preciso confirmar que a lista está completa e correta, e registrar o ano de criação, porque o artigo comenta que
instituições criadas recentemente publicam menos dados.

### Onde conferir

- **Universidades federais:** e-MEC (https://emec.mec.gov.br). Use a consulta avançada de Instituição de Ensino
  Superior, com categoria administrativa **Pública Federal**.
- **Institutos federais:** página da Rede Federal no site do MEC
  (https://www.gov.br/mec/pt-br/assuntos/ept/rede-federal).
- **Ano e lei de criação:** procure a lei no Planalto (https://www.planalto.gov.br), por exemplo "cria a
  Universidade Federal de…". A página "História" ou "Institucional" do site da instituição também costuma citar a
  lei. A Wikipédia pode servir de pista, mas confirme na fonte oficial.

### Passo a passo para cada linha

1. **consta_na_lista_oficial**: `sim` ou `nao`.
2. **nome_oficial** e **sigla_oficial**: preencha só se forem diferentes do que está na planilha.
3. **ano_criacao**: o ano da lei que criou (ou transformou) a instituição, com quatro dígitos.
4. **lei_criacao**: o número da lei, no formato `Lei 00.000/AAAA`.
5. **fonte_url**: o endereço onde você confirmou a informação.
6. Para as que a planilha marca como `em_implantacao`, anote em `observacao` se já têm site ou reitoria
   instalada.
7. **Instituições que faltam**: se encontrar na lista oficial uma universidade ou um instituto federal que não está
   na aba G, acrescente uma linha no fim, com sigla, nome, tipo e UF, e `observacao` "faltava na lista".

---

## Ao terminar

Salve a planilha no mesmo formato (.xlsx), com suas iniciais no nome do arquivo (por exemplo,
`tarefas_C_G_ABC.xlsx`), e envie para o professor.

---

*Para o responsável pelo repositório:* a amostra e a planilha são gerados por `src/tarefas_validacao.py`
(semente fixa); a classificação automática da amostra fica em `dados/validacao_gabarito.csv`, fora da planilha.

```bash
python src/tarefas_validacao.py gerar --rodada resultados/2026-12-01-r2
python src/tarefas_validacao.py importar --entrada tarefas_C_G_ABC.xlsx
python src/tarefas_validacao.py avaliar      # grava resultados/validacao_tematica.md
```

O `avaliar` calcula a precisão da regra por categoria, a proporção de conjuntos acadêmicos que a regra deixa
escapar e, com pesos de amostragem, o escopo acadêmico estimado e o kappa de Cohen por fonte.
