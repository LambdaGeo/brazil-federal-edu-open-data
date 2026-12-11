# Planilhas de validação preenchidas

- `tarefa_validacao_Suelen_original.xlsx`: planilha como entregue pela avaliadora (dez/2026).
- `tarefa_validacao_Suelen_normalizada.xlsx`: cópia usada no `importar`. Únicas mudanças na coluna `categoria`:
  - 8 valores "Ata" → `nao_academica` (regra explícita do guia: ata de conselho é não acadêmica);
  - 8 valores em texto livre fora do vocabulário apagados (C003 Servidores, C004, C007, C009, C010, C011,
    C013, C019), o que os exclui da avaliação.

- `tarefa_validacao_JLC_parcial.xlsx`: segunda avaliadora (JLC), que classificou só parte da amostra (40 linhas),
  sem alterações. Usada apenas para medir a concordância entre avaliadoras na subamostra em comum
  (`src/concordancia_parcial.py` → `resultados/validacao_concordancia_parcial.md`).

A referência da validação é a primeira avaliadora (amostra inteira). Não houve reunião de consenso.
