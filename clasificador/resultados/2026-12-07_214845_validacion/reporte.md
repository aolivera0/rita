# Evaluación en validacion

- Entrenamiento: 372 conversaciones. Evaluación: 132 conversaciones de 44 guiones.
- Texto: texto del guion. Commit: 74eb677.
- Intervalos de 95 %: Wilson para proporciones y bootstrap por guion para el F1.

| Modelo | F1 macro (IC 95 %) | Exactitud | Legítimas mal marcadas (IC 95 %) | Estafas detectadas (IC 95 %) | ECE |
|---|---|---|---|---|---|
| mayoritaria | 0.061 (0.033–0.087) | 27% | 100% (88%–100%) de 27 | 100% (90%–100%) de 36 | 0.727 |
| reglas | 0.681 (0.529–0.773) | 67% | 59% (41%–75%) de 27 | 89% (75%–96%) de 36 | — |
| naive_bayes | 0.533 (0.397–0.670) | 58% | 41% (25%–59%) de 27 | 100% (90%–100%) de 36 | 0.339 |
| regresion_logistica | 0.781 (0.652–0.875) | 78% | 33% (19%–52%) de 27 | 97% (86%–100%) de 36 | 0.511 |
| regresion_calibrada | 0.864 (0.778–0.911) | 84% | 33% (19%–52%) de 27 | 92% (78%–97%) de 36 | 0.048 |

regresion_logistica: C elegido por validación cruzada agrupada = 1

regresion_calibrada: C elegido por validación cruzada agrupada = 0.3

## F1 por clase

| Modelo | estafa | comercial | cobranza | encuesta | legitima | equivocada | no_identificable |
|---|---|---|---|---|---|---|---|
| mayoritaria | 0.43 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| reglas | 0.65 | 0.88 | 0.74 | 0.92 | 0.54 | 0.45 | 0.59 |
| naive_bayes | 0.62 | 0.48 | 0.60 | 0.47 | 0.60 | 0.56 | 0.40 |
| regresion_logistica | 0.82 | 0.79 | 0.69 | 0.92 | 0.67 | 0.92 | 0.67 |
| regresion_calibrada | 0.81 | 0.74 | 0.89 | 0.96 | 0.77 | 0.96 | 0.91 |
