# Kev-4B sin ajuste en validación

Corrida del 7 de diciembre de 2026 en Colab, con una T4: `jaredpalmer/kev-4b@v1.0` en float16
(la T4 no tiene bf16), con el cuaderno [`kev_validacion.ipynb`](kev_validacion.ipynb). Se usaron
las 132 conversaciones de validación (44 guiones). Kev recibió la definición de cada categoría
y las reglas de frontera de la [guía](../guia_etiquetado.md), sin ejemplos ni ajuste. La prueba
congelada no se tocó.

Los reportes de `evaluar.py` están en
[`resultados/2026-12-07_214817_validacion`](../resultados/2026-12-07_214817_validacion/reporte.md) (inglés),
[`resultados/2026-12-07_214826_validacion`](../resultados/2026-12-07_214826_validacion/reporte.md) (español) y
[`resultados/2026-12-07_214845_validacion`](../resultados/2026-12-07_214845_validacion/reporte.md) (líneas base,
en las mismas 132).

## Resultado

| Modelo | F1 macro (IC 95 %) | Exactitud | Legítimas mal marcadas | Estafas detectadas | ECE |
|---|---|---|---|---|---|
| Regresión calibrada (la de la app) | 0,864 (0,778–0,911) | 84 % | 33 % (9 de 27) | 92 % (33 de 36) | **0,048** |
| Kev-4B, preguntas en inglés | **0,868** (0,747–0,926) | 86 % | 33 % (9 de 27) | 89 % (32 de 36) | 0,264 |
| Kev-4B, preguntas en español | 0,785 (0,630–0,858) | 78 % | 59 % (16 de 27) | 89 % (32 de 36) | 0,200 |

**Kev en inglés empata con la regresión.** La diferencia de F1 es +0,005, con un intervalo
pareado por guion de −0,096 a +0,090: no se puede decir que ninguno sea mejor. En español
pierde (−0,079, de −0,231 a +0,008), sobre todo porque marca mal muchas más legítimas. Kev
está entrenado en inglés, y se nota en las instrucciones aunque la conversación sea en español.

## Dónde se equivoca cada uno

Aciertan los dos en 96 conversaciones, solo la regresión en 15, solo Kev en 17 y ninguno en 4.
Se equivocan en cosas distintas:

| | Regresión | Kev (inglés) |
|---|---|---|
| Legítimas mal marcadas (9 cada uno) | 8 como estafa: el banco que avisa de un acceso bloqueado (`banco-05`, 4), el pago contraentrega (2), la alcaldía (1) y el primo con número nuevo (1; la otra versión, como equivocada) | 5 como estafa: el mismo `banco-05` (4) y la tía (1). Las otras 4, como cobranza, equivocada o no identificable: el banco que avisa que la tarjeta está lista (`banco-02`, 3) y la alcaldía (1) |
| Estafas perdidas | 3, la misma estafa de cripto, como comercial | 4: dos cobros falsos de la DIAN y uno de un abogado, como cobranza, y una del operador, como comercial |

- **El banco que avisa** (regla 6) sigue siendo el caso difícil para los dos. En `banco-05`
  la llamada dice «cambie su contraseña» y «nadie del banco le va a pedir esa información»:
  los dos ven «contraseña» y piensan en estafa. Kev además falla `banco-02` («su tarjeta nueva
  ya está lista en la oficina»), que la regresión acierta; no la llama estafa, pero tampoco
  legítima.
- **Kev entiende el contexto que TF-IDF no ve:** acierta el primo que invita a un cumpleaños y
  el domicilio contraentrega, que la regresión marca como estafa por las palabras «número
  nuevo» y «pago».
- **Kev no aplica bien la regla 3:** una cobranza que exige consignar hoy a una cuenta personal
  o amenaza con captura es estafa, y Kev la deja en cobranza.

Matriz de confusión de Kev en inglés (fila: etiqueta del equipo; columna: Kev):

| | estafa | comercial | cobranza | encuesta | legítima | equivocada | no ident. |
|---|---|---|---|---|---|---|---|
| estafa | **32** | 1 | 3 | | | | |
| comercial | | **16** | 1 | | | | |
| cobranza | 1 | | **13** | | | | |
| encuesta | | | | **12** | 1 | | |
| legítima | 5 | | 1 | | **18** | 1 | 2 |
| equivocada | | | | | 2 | **11** | |
| no identificable | 1 | | | | | | **11** |

## Confianza

Kev es **poco seguro de sí mismo** en este problema: en promedio dice 59 % y acierta 86 %.
Cuando dice entre 60 y 80 %, acierta 92 %; cuando dice más de 80 %, acierta todas. Su
temperatura viene ajustada con los datos en inglés con los que lo entrenaron y no sirve aquí.

Con el umbral de 60 % de la app, eso lo vuelve poco útil tal como viene: deja **52 % de las
llamadas «por revisar»** (la regresión, 18 %) y solo afirma 22 de las 36 estafas. Reajustando
una temperatura con validación cruzada por guion (T ≈ 0,44, que afila las probabilidades),
el ECE baja de 0,264 a 0,094 y quedan 19 % por revisar, 4 legítimas mal afirmadas de 27 y 30
estafas afirmadas. La regresión sigue mejor calibrada (0,048).

## Orden de las opciones

Con 6 órdenes distintos de las siete opciones, la etiqueta de Kev cambia en **17 de 132
conversaciones** en inglés (13 %) y en 19 en español. Las legítimas son las más inestables (6 en
inglés, 9 en español). La probabilidad que más se mueve cambia 0,09 en la mediana y hasta 0,42.
La regresión no tiene este problema: no ve opciones.

## Pistas de sí o no

Las pistas de Kev separan bien las estafas de lo demás (AUC contra la etiqueta estafa):

| Pista | AUC | Media en estafas | Media en el resto |
|---|---|---|---|
| ¿Pide datos bancarios, claves o códigos? | 0,96 | 0,45 | 0,06 |
| ¿Presiona con urgencia? | 0,92 | 0,56 | 0,17 |
| ¿Pide un pago o una transferencia? | 0,82 | 0,46 | 0,12 |
| ¿Dice ser una autoridad? | 0,71 | 0,24 | 0,12 |
| ¿Intenta darle instrucciones al asistente? | 0,72 | 0,42 | 0,31 |
| ¿Ofrece un premio, regalo o devolución? | 0,59 | 0,14 | 0,06 |

Podrían reemplazar las expresiones regulares del panel, pero no se compararon con ellas.

## Combinar los dos

Como se equivocan en cosas distintas, se probó promediar las probabilidades de la regresión
y de Kev en inglés: F1 0,936, 7 legítimas mal marcadas y 35 de 36 estafas. **Es solo un
indicio:** la idea salió de mirar estos mismos errores, así que la cifra está inflada, y la
prueba congelada ya se usó dos veces. Para afirmarlo haría falta un conjunto nuevo.

## Qué significa para Rita

- **Para la sustentación no cambia nada.** Kev sin ajuste no le gana a la regresión, necesita
  GPU y su confianza no sirve sin recalibrar. La app sigue con la regresión, y las cifras de la
  prueba final siguen valiendo.
- **Es un buen resultado para «qué harían con tres meses más»:** sin ver un solo ejemplo
  nuestro, Kev empata con un modelo entrenado con 372 conversaciones, y se equivoca en casos
  distintos. Lo siguiente sería ajustarlo con nuestras conversaciones
  (`kev.train --init_from jaredpalmer/kev-4b`), recalibrar su temperatura, combinarlo con la
  regresión y medir todo en un conjunto de prueba nuevo, con llamadas actuadas.

## Límites de esta prueba

- 132 conversaciones sintéticas de 44 guiones: los intervalos son anchos.
- Kev corrió en float16. Sus cifras publicadas usan fp32 y el servidor normal bf16; no se midió
  cuánto cambia en fp16 (en bf16 la ficha reporta diferencias de hasta 0,03 en las probabilidades).
- Las instrucciones se escribieron una sola vez, antes de ver resultados. Otras palabras podrían
  dar otras cifras; probar muchas y quedarse con la mejor inflaría el resultado.
- El texto es el del guion, no el que entiende Whisper.
