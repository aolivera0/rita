# Evaluación en prueba

- Entrenamiento: 504 conversaciones. Evaluación: 118 conversaciones de 40 guiones.
- Texto: texto del guion. Commit: a472578.
- Intervalos de 95 %: Wilson para proporciones y bootstrap por guion para el F1.

| Modelo | F1 macro (IC 95 %) | Exactitud | Legítimas mal marcadas (IC 95 %) | Estafas detectadas (IC 95 %) | ECE |
|---|---|---|---|---|---|
| mayoritaria | 0.067 (0.038–0.096) | 31% | 100% (87%–100%) de 26 | 100% (90%–100%) de 36 | 0.695 |
| reglas | 0.510 (0.311–0.601) | 47% | 96% (81%–99%) de 26 | 69% (53%–82%) de 36 | — |
| naive_bayes | 0.612 (0.492–0.735) | 65% | 58% (39%–74%) de 26 | 97% (86%–100%) de 36 | 0.303 |
| regresion_logistica | 0.854 (0.679–0.915) | 83% | 31% (17%–50%) de 26 | 89% (75%–96%) de 36 | 0.627 |
| regresion_calibrada | 0.863 (0.725–0.934) | 84% | 31% (17%–50%) de 26 | 94% (82%–98%) de 36 | 0.067 |

regresion_logistica: C elegido por validación cruzada agrupada = 0.3

regresion_calibrada: C elegido por validación cruzada agrupada = 3

## F1 por clase

| Modelo | estafa | comercial | cobranza | encuesta | legitima | equivocada | no_identificable |
|---|---|---|---|---|---|---|---|
| mayoritaria | 0.47 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| reglas | 0.46 | 0.48 | 0.48 | 0.75 | 0.07 | 0.53 | 0.80 |
| naive_bayes | 0.69 | 0.44 | 0.85 | 0.89 | 0.48 | 0.94 | 0.00 |
| regresion_logistica | 0.82 | 0.67 | 0.90 | 0.95 | 0.75 | 1.00 | 0.89 |
| regresion_calibrada | 0.84 | 0.73 | 0.97 | 1.00 | 0.71 | 1.00 | 0.80 |
