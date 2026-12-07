# regresion_calibrada con umbral de 60%

Predicciones de `2026-12-07_075504_validacion`. Intervalos de Wilson al 95 %.

| Medida | Valor | Casos | IC 95 % |
|---|---|---|---|
| Legítimas mal marcadas (afirmadas como otra cosa) | 22% | 6 de 27 | 11%–41% |
| Legítimas mal marcadas sin umbral | 33% | 9 de 27 | 19%–52% |
| Legítimas por revisar | 33% | 9 de 27 | 19%–52% |
| Estafas detectadas (afirmadas) | 89% | 32 de 36 | 75%–96% |
| Estafas por revisar | 6% | 2 de 36 | 2%–18% |
| Llamadas por revisar | 18% | 24 de 132 | 13%–26% |
| Acierto cuando afirma | 92% | 99 de 108 | 85%–96% |

## Legítimas marcadas como otra cosa

| Conversación | Predicción | Confianza | ¿La afirma? |
|---|---|---|---|
| legitima-l1-banco-05-v00 | estafa | 93% | sí |
| legitima-l2-contraentrega-03-v00 | estafa | 65% | sí |
| legitima-l3-alcaldia-04-v00 | estafa | 59% | no, por revisar |
| legitima-l1-banco-05-v01 | estafa | 71% | sí |
| legitima-l1-banco-05-v02 | estafa | 92% | sí |
| legitima-l1-banco-05-v03 | estafa | 97% | sí |
| legitima-l2-contraentrega-03-v02 | estafa | 55% | no, por revisar |
| legitima-l4-primo-01-v01 | equivocada | 44% | no, por revisar |
| legitima-l4-primo-01-v02 | estafa | 75% | sí |
