# Evaluación en prueba

- Entrenamiento: 504 conversaciones. Evaluación: 118 conversaciones de 40 guiones.
- Texto: entrena con el guion, evalúa con transcripciones (prueba_small.jsonl). Commit: a472578.
- Intervalos de 95 %: Wilson para proporciones y bootstrap por guion para el F1.

| Modelo | F1 macro (IC 95 %) | Exactitud | Legítimas mal marcadas (IC 95 %) | Estafas detectadas (IC 95 %) | ECE |
|---|---|---|---|---|---|
| mayoritaria | 0.067 (0.038–0.096) | 31% | 100% (87%–100%) de 26 | 100% (90%–100%) de 36 | 0.695 |
| reglas | 0.463 (0.283–0.550) | 43% | 96% (81%–99%) de 26 | 69% (53%–82%) de 36 | — |
| naive_bayes | 0.576 (0.461–0.701) | 64% | 50% (32%–68%) de 26 | 100% (90%–100%) de 36 | 0.275 |
| regresion_logistica | 0.784 (0.635–0.849) | 78% | 38% (22%–57%) de 26 | 94% (82%–98%) de 36 | 0.581 |
| regresion_calibrada | 0.758 (0.630–0.832) | 76% | 31% (17%–50%) de 26 | 94% (82%–98%) de 36 | 0.099 |

regresion_logistica: C elegido por validación cruzada agrupada = 0.3

regresion_calibrada: C elegido por validación cruzada agrupada = 3

## F1 por clase

| Modelo | estafa | comercial | cobranza | encuesta | legitima | equivocada | no_identificable |
|---|---|---|---|---|---|---|---|
| mayoritaria | 0.47 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| reglas | 0.45 | 0.40 | 0.43 | 0.75 | 0.07 | 0.53 | 0.62 |
| naive_bayes | 0.69 | 0.44 | 0.83 | 0.67 | 0.52 | 0.88 | 0.00 |
| regresion_logistica | 0.85 | 0.52 | 0.84 | 0.89 | 0.64 | 1.00 | 0.75 |
| regresion_calibrada | 0.84 | 0.48 | 0.86 | 0.89 | 0.63 | 1.00 | 0.62 |
