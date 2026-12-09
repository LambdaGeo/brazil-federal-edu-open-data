# Guia da tarefa de validação

## O que é esta tarefa

O projeto analisa os dados abertos publicados pelas universidades e pelos institutos federais. São milhares de
conjuntos de dados, e não dá para ler um por um. Por isso, um programa classificou cada conjunto **pelas palavras
do título**: se o título fala em "docentes", o conjunto vai para a coleção de docentes; se fala em "curso", para a
de cursos, e assim por diante.

Essa regra é rápida, mas erra. Ela pode, por exemplo:

- chamar de "cursos" uma ata de conselho que apenas cita cursos;
- chamar de "docentes" uma lista de servidores técnico-administrativos;
- deixar passar um conjunto acadêmico cujo título não tem nenhuma das palavras procuradas.

A tarefa é classificar **100 conjuntos sorteados**, com calma e olhando o conteúdo. **Duas pessoas** fazem a
mesma tarefa, nas mesmas 100 linhas, cada uma por conta própria. A classificação das duas será a referência
para medir quanto a regra acerta e quanto erra, e a comparação entre as duas mostra se a classificação humana é
confiável. O resultado entra no artigo como uma tabela de validação do método.

| | |
|---|---|
| Arquivo | `tarefa_validacao.xlsx` (cada pessoa recebe a sua cópia) |
| Linhas | as mesmas 100 linhas para as duas pessoas |
| Tempo estimado | 4 a 5 horas por pessoa (pode ser feito em várias sessões) |
| Ao terminar | cada pessoa salva como `tarefa_validacao_SUASINICIAIS.xlsx` e envia ao professor, em .xlsx (não em .csv) |
| Depois | uma reunião curta das duas, só para os casos em que discordaram |

## A regra mais importante: classifique às cegas

A planilha **não mostra** como o programa classificou cada conjunto, de propósito. Não procure essa informação
no repositório, nos resultados do projeto ou com colegas. Se você souber a resposta do programa, tende a
concordar com ela sem perceber, e a validação perde o valor.

## Trabalhando em dupla

1. **Cada pessoa preenche a sua própria cópia da planilha, sozinha.** Não combinem respostas, não comparem
   planilhas e não discutam casos enquanto a tarefa estiver em andamento. Se as duas pessoas conversarem durante o
   trabalho, as classificações deixam de ser independentes, e a comparação perde o sentido.
2. **Dúvidas durante o trabalho**: consulte este guia. Se ele não resolver, escolha a opção mais próxima, explique em
   `observacao` e anote o caso para levar ao professor, não ao colega.
3. **Ao terminar**, cada pessoa envia a sua planilha ao professor.
4. **Reunião de consenso**: o professor envia às duas a lista das linhas em que discordaram (em geral, uma parte
   pequena). As duas revisam juntas cada uma delas, abrindo de novo o link, e decidem uma categoria final. Só então
   podem conversar sobre os casos.

Discordar não é erro: alguns conjuntos são mesmo ambíguos, e medir isso faz parte da validação.

## A planilha

A planilha tem três abas:

1. **Instruções**: resumo deste guia e uma linha de exemplo.
2. **Categorias**: o que é cada categoria, com exemplos, e **17 exemplos resolvidos**. Deixe esta aba à mão.
3. **Classificação**: os 100 conjuntos. É aqui que você trabalha.

Na aba Classificação:

- As colunas **cinza** já vêm preenchidas (código da linha, fonte, instituição, título e link). Não altere.
- As colunas **amarelas** são as que você preenche.
- Nas colunas com **seta** (`link_abre`, `categoria` e `o_que_traz`), escolha um valor da lista; o programa recusa
  outros valores. Não digite com as suas palavras: um valor fora da lista não pode ser lido na análise.
- Prefira **Excel ou LibreOffice no computador**. Se usar o Google Planilhas, confira antes de começar se essas três
  colunas mostram a seta da lista. Se não mostrarem, avise o professor antes de continuar.
- Não apague colunas nem mude a ordem das linhas. Pode usar os filtros do cabeçalho à vontade.

## Passo a passo para cada linha

1. **Clique no link.** Ele abre a página do conjunto, no portal da instituição ou no dados.gov.br.
2. **link_abre**: `sim` se a página abriu; `nao` se não abriu. Se não abrir, tente de novo em outro momento. Se
   continuar sem abrir, marque `nao`, preencha só `observacao`, `verificado_por` e `data_verificacao`, e passe
   para a próxima linha.
3. **Olhe o conteúdo**: leia o título e a descrição. Se ainda houver dúvida, veja os nomes dos arquivos ou abra
   um deles e olhe as primeiras linhas.
4. **categoria**: escolha **uma das nove opções da lista** (tabela "As categorias", abaixo). Não descreva o assunto
   com as suas palavras, como "Ata" ou "Servidores": encaixe o conjunto na opção mais próxima. Se tratar de mais de
   um assunto, escolha o principal.
5. **o_que_traz**: o que o conjunto oferece (tabela "O que o conjunto traz", abaixo). Responda em todas as linhas,
   mesmo quando o arquivo não abrir: decida pelo título e pela descrição e anote a dúvida em `observacao`.
6. **observacao**: escreva o que ajudar a entender a sua decisão, principalmente nos casos difíceis.
7. **verificado_por**: suas iniciais. **data_verificacao**: a data, no formato AAAA-MM-DD (por exemplo,
   2026-12-05). Preencha os dois em todas as linhas feitas.

## As categorias

| Valor na lista | Use quando o conjunto trata de… | Exemplos |
|---|---|---|
| `cursos` | cursos oferecidos | cursos de graduação, cursos técnicos, matriz curricular, projeto pedagógico |
| `docentes_professores` | professores | docentes ativos, titulação dos professores |
| `discentes_estudantes` | estudantes | alunos matriculados, ingressantes, egressos, concluintes |
| `projetos_pesquisa_extensao` | projetos de pesquisa, extensão ou iniciação científica | projetos de extensão, bolsistas de iniciação científica |
| `grupos_pesquisa` | grupos de pesquisa | grupos certificados no CNPq |
| `tcc_dissertacoes_teses` | trabalhos acadêmicos de conclusão | TCCs, monografias, dissertações, teses |
| `unidades_academicas` | unidades acadêmicas | departamentos, centros, institutos, campi |
| `outra_academica` | outro tema de ensino ou pesquisa | turmas, estágios, processo seletivo, editais, assistência estudantil |
| `nao_academica` | gestão e assuntos administrativos | contratos, orçamento, diárias, patrimônio, atas de conselho, técnicos-administrativos |

## O que o conjunto traz

Esta coluna responde a uma pergunta simples: **o conjunto traz os dados de cada pessoa, curso ou projeto, ou só a
quantidade?** Muitas instituições publicam, por exemplo, apenas o número de docentes por campus, e não a lista de
docentes. Essa diferença importa: com uma lista, dá para analisar e cruzar dados; com só o total, não.

| Valor na lista | Use quando… | Exemplos |
|---|---|---|
| `lista_de_registros` | há uma linha por pessoa, curso, projeto ou trabalho | lista de docentes com nome e cargo; cursos com código e turno; projetos com título e coordenador |
| `so_totais` | há só quantidades, contagens ou percentuais, sem os registros | número de docentes por campus; quantidade de alunos por curso; taxa de evasão |
| `documento_ou_texto` | não é uma tabela de dados | ata, relatório, edital, plano, portaria |

Como decidir: abra um arquivo do conjunto e olhe as primeiras linhas. Se cada linha tiver um nome (de pessoa, curso
ou projeto), é `lista_de_registros`. Se as linhas tiverem só nomes de grupos (campus, curso, ano) seguidos de
números, é `so_totais`. Um conjunto pode ser `lista_de_registros` mesmo sem o nome das pessoas, desde que cada linha
seja uma pessoa (por exemplo, com matrícula ou código).

## Exemplos resolvidos

| Título do conjunto (exemplo) | categoria | o_que_traz / observação |
|---|---|---|
| Docentes ativos 2025 | `docentes_professores` | `lista_de_registros` (uma linha por professor) |
| Quantitativo de docentes por campus | `docentes_professores` | `so_totais` (só a quantidade, sem a lista) |
| Servidores por cargo (docentes e técnicos) | `docentes_professores` | `lista_de_registros`; anotar "inclui técnicos" (só se der para separar os professores pelo cargo) |
| Relação de técnicos-administrativos | `nao_academica` | `lista_de_registros` |
| Quantitativo de alunos por curso | `discentes_estudantes` | `so_totais` |
| Estudantes matriculados 2025.1 | `discentes_estudantes` | `lista_de_registros` |
| Taxa de evasão por curso | `discentes_estudantes` | `so_totais` |
| Cursos de graduação ofertados | `cursos` | `lista_de_registros` (uma linha por curso) |
| Dissertações e teses defendidas | `tcc_dissertacoes_teses` | `lista_de_registros` |
| Projetos de extensão aprovados | `projetos_pesquisa_extensao` | `lista_de_registros` |
| Bolsistas de iniciação científica | `projetos_pesquisa_extensao` | `lista_de_registros` |
| Grupos de pesquisa certificados | `grupos_pesquisa` | `lista_de_registros` |
| Departamentos e centros acadêmicos | `unidades_academicas` | `lista_de_registros` |
| Turmas ofertadas no semestre | `outra_academica` | `lista_de_registros` |
| Editais de iniciação científica | `outra_academica` | `documento_ou_texto` (são editais, não projetos) |
| Ata da sessão do CONSEPE nº 700 | `nao_academica` | `documento_ou_texto` (ata de conselho, mesmo que cite cursos) |
| Contratos vigentes; diárias e passagens | `nao_academica` | `lista_de_registros` |
| Relatório de gestão da pró-reitoria de graduação | `nao_academica` | `documento_ou_texto` (é sobre a gestão, não sobre cursos ou alunos) |

## Casos difíceis

- **Decida pelo conteúdo, não por quem publicou.** Um conjunto publicado pela pró-reitoria de ensino pode ser um
  contrato; um publicado pela reitoria pode ser uma lista de cursos.
- **Atas e resoluções de conselhos** (CONSEPE, CONSUNI, Conselho Diretor): `nao_academica`, mesmo que falem de
  cursos ou de ensino. O conjunto é sobre o funcionamento do conselho.
- **Listas de servidores**: se dá para separar os professores (por exemplo, uma coluna de cargo com
  "professor"), use `docentes_professores` e anote "inclui técnicos". Se for só de técnicos, ou não permitir
  separar, use `nao_academica`.
- **Conjuntos com vários arquivos**: classifique o conjunto como um todo, pelo assunto da maioria dos arquivos.
- **Dados só em PDF**: classifique do mesmo jeito, pelo conteúdo. Se o PDF tiver uma tabela com um nome por
  linha, `o_que_traz` é `lista_de_registros`; se for um texto corrido, `documento_ou_texto`.
- **Conjunto com lista e totais** (por exemplo, a lista de docentes e um resumo por campus): use
  `lista_de_registros`, que é a informação mais completa.
- **Página que pede login ou senha**: `link_abre` = `nao`, e anote "pede login".
- **Conjunto vazio, sem arquivos**: classifique pelo título e pela descrição e anote "sem arquivos".
- **Nenhuma categoria serve bem**: escolha a mais próxima e explique em `observacao`. Casos duvidosos bem
  explicados valem mais que uma classificação forçada.

## Perguntas frequentes

**Preciso abrir os arquivos de todos os conjuntos?**
Não. Na maioria dos casos, o título e a descrição bastam. Abra os arquivos só quando houver dúvida, por exemplo,
para saber se é `lista_de_registros` ou `so_totais`.

**Posso perguntar ao meu colega como ele classificou um caso?**
Não, até as duas planilhas serem entregues. A reunião de consenso existe justamente para isso, depois.

**Posso fazer em várias sessões?**
Sim. Salve com frequência. Use o filtro da coluna `verificado_por` para ver as linhas que faltam.

**E se eu discordar de algum exemplo deste guia?**
Siga o guia, para que a classificação seja consistente, e anote a sua opinião em `observacao`.

**Encontrei um caso que o guia não resolve. O que faço?**
Escolha a opção mais próxima, explique em `observacao` e avise o professor (não o colega), para o caso ser
acrescentado ao guia.
