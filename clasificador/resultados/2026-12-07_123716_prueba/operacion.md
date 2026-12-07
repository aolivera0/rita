# regresion_calibrada con umbral de 60%

Predicciones de `2026-12-07_123716_prueba`. Intervalos de Wilson al 95 %.

| Medida | Valor | Casos | IC 95 % |
|---|---|---|---|
| Legítimas mal marcadas (afirmadas como otra cosa) | 23% | 6 de 26 | 11%–42% |
| Legítimas mal marcadas sin umbral | 31% | 8 de 26 | 17%–50% |
| Legítimas por revisar | 12% | 3 de 26 | 4%–29% |
| Estafas detectadas (afirmadas) | 94% | 34 de 36 | 82%–98% |
| Estafas por revisar | 0% | 0 de 36 | 0%–10% |
| Llamadas por revisar | 14% | 17 de 118 | 9%–22% |
| Acierto cuando afirma | 91% | 92 de 101 | 84%–95% |

## Legítimas marcadas como otra cosa

| Conversación | Predicción | Confianza | ¿La afirma? |
|---|---|---|---|
| legitima-l1-banco-01-v00 | estafa | 99% | sí |
| legitima-l1-banco-01-v01 | estafa | 84% | sí |
| legitima-l1-banco-01-v02 | estafa | 100% | sí |
| legitima-l1-banco-01-v03 | estafa | 67% | sí |
| legitima-l2-internacional-04-v01 | estafa | 70% | sí |
| legitima-l2-internacional-04-v02 | estafa | 56% | no, por revisar |
| legitima-l4-papa-03-v01 | estafa | 74% | sí |
| legitima-l4-papa-03-v02 | estafa | 51% | no, por revisar |
