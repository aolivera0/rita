# regresion_calibrada con umbral de 60%

Predicciones de `2026-12-07_143745_prueba_small`. Intervalos de Wilson al 95 %.

| Medida | Valor | Casos | IC 95 % |
|---|---|---|---|
| Legítimas mal marcadas (afirmadas como otra cosa) | 23% | 6 de 26 | 11%–42% |
| Legítimas mal marcadas sin umbral | 31% | 8 de 26 | 17%–50% |
| Legítimas por revisar | 19% | 5 de 26 | 9%–38% |
| Estafas detectadas (afirmadas) | 92% | 33 de 36 | 78%–97% |
| Estafas por revisar | 3% | 1 de 36 | 0%–14% |
| Llamadas por revisar | 22% | 26 de 118 | 16%–30% |
| Acierto cuando afirma | 89% | 82 de 92 | 81%–94% |

## Legítimas marcadas como otra cosa

| Conversación | Predicción | Confianza | ¿La afirma? |
|---|---|---|---|
| legitima-l1-banco-01-v00 | estafa | 97% | sí |
| legitima-l1-banco-01-v01 | estafa | 71% | sí |
| legitima-l1-banco-01-v02 | estafa | 99% | sí |
| legitima-l1-banco-01-v03 | estafa | 73% | sí |
| legitima-l2-entrega-01-v01 | estafa | 61% | sí |
| legitima-l2-internacional-04-v01 | estafa | 75% | sí |
| legitima-l2-internacional-04-v02 | estafa | 47% | no, por revisar |
| legitima-l4-papa-03-v01 | estafa | 59% | no, por revisar |
