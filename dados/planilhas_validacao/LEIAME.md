# Planilhas de validação preenchidas

Todas foram preenchidas sem acesso à classificação automática (`dados/validacao_gabarito.csv`).

- `tarefa_validacao_Andre.xlsx`: primeiro avaliador (Andre), amostra inteira, como entregue e sem alterações
  (todos os valores dentro das listas). É a **referência** da validação (`avaliar --referencia Andre`): 94
  conjuntos válidos.
- `tarefa_validacao_Suelen_original.xlsx`: segunda avaliadora (Suelen), amostra inteira, como entregue.
- `tarefa_validacao_Suelen_normalizada.xlsx`: cópia usada no `importar`. Únicas mudanças na coluna `categoria`:
  - 8 valores "Ata" → `nao_academica` (regra explícita do guia: ata de conselho é não acadêmica);
  - 8 valores em texto livre fora do vocabulário apagados (C003 Servidores, C004, C007, C009, C010, C011,
    C013, C019), o que os exclui da avaliação.
- `tarefa_validacao_JLC_parcial.xlsx`: terceira avaliadora (JLC), que classificou parte da amostra (40 linhas),
  sem alterações.

Suelen e JLC servem para medir a concordância entre avaliadores, calculada pelo `avaliar` nas linhas em comum.
Não houve reunião de consenso. Com a Suelen como referência, os resultados estão em
`resultados/validacao_tematica_ref_Suelen.md` (análise de sensibilidade).
