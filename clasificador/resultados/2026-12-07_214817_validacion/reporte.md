# Evaluación en validacion

- Entrenamiento: 372 conversaciones. Evaluación: 132 conversaciones de 44 guiones.
- Texto: texto del guion. Commit: 74eb677.
- Intervalos de 95 %: Wilson para proporciones y bootstrap por guion para el F1.

| Modelo | F1 macro (IC 95 %) | Exactitud | Legítimas mal marcadas (IC 95 %) | Estafas detectadas (IC 95 %) | ECE |
|---|---|---|---|---|---|
| kev-4b-en | 0.868 (0.747–0.926) | 86% | 33% (19%–52%) de 27 | 89% (75%–96%) de 36 | 0.264 |

## F1 por clase

| Modelo | estafa | comercial | cobranza | encuesta | legitima | equivocada | no_identificable |
|---|---|---|---|---|---|---|---|
| kev-4b-en | 0.85 | 0.94 | 0.81 | 0.96 | 0.75 | 0.88 | 0.88 |
