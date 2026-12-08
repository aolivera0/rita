# Evaluación en validacion

- Entrenamiento: 372 conversaciones. Evaluación: 132 conversaciones de 44 guiones.
- Texto: texto del guion. Commit: 74eb677.
- Intervalos de 95 %: Wilson para proporciones y bootstrap por guion para el F1.

| Modelo | F1 macro (IC 95 %) | Exactitud | Legítimas mal marcadas (IC 95 %) | Estafas detectadas (IC 95 %) | ECE |
|---|---|---|---|---|---|
| kev-4b-es | 0.785 (0.630–0.858) | 78% | 59% (41%–75%) de 27 | 89% (75%–96%) de 36 | 0.200 |

## F1 por clase

| Modelo | estafa | comercial | cobranza | encuesta | legitima | equivocada | no_identificable |
|---|---|---|---|---|---|---|---|
| kev-4b-es | 0.82 | 0.91 | 0.81 | 0.92 | 0.54 | 0.74 | 0.76 |
