# Validação da classificação temática (87 conjuntos classificados)

Avaliadores: Suelen (linhas divididas entre eles).

## Precisão da regra por categoria
| categoria         |   n |   precisao_% |   academico_para_o_humano_% |
|:------------------|----:|-------------:|----------------------------:|
| cursos            |   9 |         33.3 |                        88.9 |
| docentes          |   6 |         33.3 |                        50   |
| discentes         |  10 |         70   |                        90   |
| projetos_pesquisa |   9 |         55.6 |                       100   |
| grupos_pesquisa   |   9 |         88.9 |                       100   |
| monografias       |   9 |        100   |                       100   |
| unidades          |   8 |         25   |                        62.5 |

Entre os 27 conjuntos que a regra considerou não acadêmicos, o humano considerou acadêmicos 33.3% (conjuntos acadêmicos que a regra deixa escapar).

## dados_gov_br
Escopo acadêmico estimado: regra 38.9%; humano 61.7% (IC 95%: 45.4–78.3%).
Concordância (ponderada): 66.4% (IC 95%: 50.1–82.9%); kappa de Cohen: 0.36 (IC 95%: 0.10–0.66).

## portal_proprio
Escopo acadêmico estimado: regra 38.8%; humano 41.3% (IC 95%: 25.5–58.3%).
Concordância (ponderada): 76.3% (IC 95%: 58.5–92.1%); kappa de Cohen: 0.51 (IC 95%: 0.16–0.83).

Intervalos: bootstrap estratificado por fonte e estrato, 2000 réplicas, semente 20261201.

## O que os conjuntos acadêmicos trazem (lista de registros, só totais ou documento)
individual = lista de registros; agregado = só totais; nao_se_aplica = documento ou texto.
| categoria_ref     |    |   agregado |   individual |   nao_se_aplica |   Total |
|:------------------|---:|-----------:|-------------:|----------------:|--------:|
| cursos            |  0 |          1 |            2 |               0 |       3 |
| discentes         |  4 |          4 |            3 |               0 |      11 |
| docentes          |  2 |          0 |            1 |               0 |       3 |
| grupos_pesquisa   |  2 |          0 |            5 |               1 |       8 |
| monografias       |  4 |          1 |            4 |               0 |       9 |
| outra_academica   |  3 |          6 |            6 |               0 |      15 |
| projetos_pesquisa |  1 |          2 |            7 |               0 |      10 |
| unidades          |  1 |          0 |            1 |               0 |       2 |
| Total             | 17 |         14 |           29 |               1 |      61 |

