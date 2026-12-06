# Frente 1 · Datos y clasificador

Todo lo necesario para construir el conjunto de datos de Rita, etiquetarlo entre los tres,
partirlo sin fugas y medir los modelos contra sus líneas base. Responde a dos criterios de
la rúbrica del jurado: **Evidencia** (línea base, métrica justificada, resultados
reproducibles) y **Uso del curso** (qué se escogió y qué se descartó).

## Instalación

```bash
cd clasificador
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Sin uv: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`. Todos los
comandos de abajo se corren desde `clasificador/` con `.venv/bin/python`.

## El flujo, paso a paso

```
guiones.jsonl ──generar_variaciones──► conversaciones.jsonl ──exportar_etiquetado──► etiquetas/<cada uno>.csv
                                                                                              │
resultados/ ◄──evaluar── particion.json (+ .lock) ◄──particionar── etiquetas_finales.csv ◄──acuerdo
```

1. **Escribir guiones** en `datos/guiones.jsonl`, uno por línea, siguiendo la
   [guía de etiquetado](guia_etiquetado.md) (sección «Cómo escribir guiones»):

   ```json
   {"guion_id": "estafa-banco-01", "categoria": "estafa", "autor": "aolivera0", "referencia": "llamada que recibió mi mamá, oct. 2026", "turnos": ["Buenas tardes, le hablo del área de seguridad de su banco.", "Para bloquear la compra necesito el código que le acaba de llegar."]}
   ```

   Los campos `modalidad` (código del [catálogo](modalidades_colombia.md), p. ej. `E5`) y
   `dificil` (`true` para los casos difíciles) son opcionales y sirven para analizar
   errores. Revisen el formato con `python validar.py`.

   **Estado:** hay 140 guiones borrador (`autor: claude-borrador`), escritos con IA a
   partir del catálogo: 42 de estafa, 30 legítimas, 16 comerciales, 16 cobranzas, 12
   encuestas, 12 equivocadas y 12 no identificables, con 25–47 % de casos difíciles por
   categoría. Cada uno tiene 3 variaciones (`fuente: llm:claude-opus-5.5`): una corta de 2
   turnos, una larga de 6 y una menos obvia, para que el largo no delate la categoría (un
   árbol que solo mira el largo baja de F1 0,40 sobre los guiones a 0,28 con las
   variaciones). Además hay 72 guiones cortos
   (`…-corto-…`), sin variaciones: tres respuestas de pocas palabras a las preguntas de Rita,
   como en las llamadas reales de prueba. La partición ya está en `particion.json`, sin
   congelar. En total hay 212 guiones y 632 conversaciones listas para etiquetar. El equipo debe
   revisarlas, corregir lo que no suene real y agregar guiones propios (llamadas que hayan
   recibido). Se prefieren más guiones con pocas variaciones que pocos guiones con muchas:
   lo que hace confiable la prueba es el número de guiones distintos.

2. **Generar variaciones** (3 por guion) con un modelo de lenguaje:

   ```bash
   python generar_variaciones.py --solo-prompts prompts/ --por-guion 3   # sin API: pegar en cualquier chat
   python generar_variaciones.py --importar prompts/ --fuente llm:gemini-web
   ```

   O, con una clave de API gratuita, `LLM_API_KEY=... python generar_variaciones.py`. Cada
   guion entra también como su propia conversación (`-v00`). **Hay que declararlo en el
   informe** (sección de uso de IA).

3. **Etiquetar a ciegas.** Las hojas ya están generadas; los pasos para el equipo están en
   [ETIQUETAR.md](ETIQUETAR.md). Cada hoja muestra solo un código opaco y el texto de quien
   llama, no el id (que delata la categoría del guion). Se generaron así:

   ```bash
   python exportar_etiquetado.py --anotador aolivera0 --parte 1/3 --comunes prueba
   python exportar_etiquetado.py --anotador jpastranar --parte 2/3 --comunes prueba
   python exportar_etiquetado.py --anotador dromeroo --parte 3/3 --comunes prueba
   ```

   Las comunes son las 118 conversaciones del conjunto de prueba: las etiquetan los tres (con
   ellas se calcula el kappa) y van primero en cada hoja. El resto se reparte en tercios.
   Sin `--parte` y `--comunes`, cada uno etiqueta todo (doble etiquetado completo).

4. **Medir el acuerdo y armar las etiquetas finales:**

   ```bash
   python acuerdo.py
   ```

   Escribe `resultados/acuerdo.md` (kappa por par y desacuerdos más frecuentes) y
   `datos/desacuerdos.csv`. Los desacuerdos se discuten entre los tres y la decisión se
   anota en `datos/resoluciones.csv` (`codigo,etiqueta,razon`); luego se vuelve a correr.
   Si un desacuerdo se repite mucho, se aclara la regla en la guía.

5. **Partir por guion** y, cuando ya no vayan a cambiar los datos de prueba, **congelar**:

   ```bash
   python particionar.py            # 60/20/20 por categoría; los ya asignados no se mueven
   python particionar.py --congelar # desde aquí ningún guion nuevo entra a prueba
   ```

   Congelen después de generar las variaciones de todos los guiones de prueba: editar o
   agregar una conversación de prueba después de congelar bloquea la evaluación final.

6. **Evaluar** en validación, todas las veces que quieran:

   ```bash
   python evaluar.py
   python evaluar.py --transcripciones datos/transcripciones.jsonl   # texto que entendió Whisper
   python evaluar.py --predicciones kev_validacion.csv --nombre kev-4b
   ```

   Cada corrida queda en `resultados/<fecha>_validacion/` con `reporte.md`,
   `metricas.json` y las predicciones de cada modelo (para analizar errores).

7. **Prueba final, una sola vez,** con todo decidido:

   ```bash
   python evaluar.py --conjunto prueba --confirmo-prueba
   ```

   Entrena con entrenamiento + validación, verifica que la prueba congelada no cambió y
   deja constancia en `resultados/uso_prueba.log`.

## Qué mide `evaluar.py` y por qué

| Métrica | Por qué |
|---|---|
| **Legítimas mal marcadas** (IC Wilson 95 %) | La cifra principal. Marcar como estafa o spam la llamada del médico hace que el usuario la pierda; dejar pasar un spam solo le cuesta revisarlo. |
| **Estafas detectadas** (recall, IC Wilson 95 %) | El segundo error más caro. |
| **F1 macro** (IC bootstrap por guion) | Las clases están desbalanceadas y todas importan; la exactitud premia acertar las frecuentes. |
| **ECE** (error de calibración esperado) | Mostramos la confianza al usuario y elegimos umbrales con ella: si dice 90 %, debe acertar ~90 %. |
| F1 por clase | Para ver dónde falla cada modelo. |

Los intervalos importan porque los conjuntos son pequeños: con 18 legítimas en validación,
un solo error mueve la cifra 5,5 puntos. El bootstrap remuestrea guiones enteros, porque
las variaciones de un guion no son independientes.

## Líneas base (semanas 5 y 6)

| Modelo | Qué es |
|---|---|
| `mayoritaria` | Siempre la clase más frecuente. El piso absoluto. |
| `reglas` | Palabras clave escritas a mano, en el orden de la guía. Lo que haría alguien sin aprendizaje automático. |
| `naive_bayes` | Naïve Bayes multinomial sobre conteos de palabras y pares de palabras. |
| `regresion_logistica` | TF-IDF + regresión logística, con C elegido por validación cruzada agrupada por guion. La línea base de la propuesta. |
| `regresion_calibrada` | La anterior con pedazos de palabra (3 a 5 letras) y confianza calibrada. **La que usa la app y la que Kev tiene que superar.** |

Kev corre aparte (Colab o Kaggle, necesita GPU). Su cuaderno solo tiene que escribir un CSV
con `id`, `etiqueta` y `prob_<categoria>` para el conjunto de validación, y `evaluar.py
--predicciones` lo mide con exactamente las mismas métricas.

## El modelo de la app

```bash
python entrenar.py
```

Entrena `regresion_calibrada` con los guiones de entrenamiento y validación (nunca los de
prueba) y la guarda en `modelo/`, fuera de git. La app lo hace sola al arrancar si los
datos o el código cambiaron. Usa `etiquetas_finales.csv`; lo que no esté ahí toma la
categoría del guion y el modelo queda marcado como provisional.

**Cómo se escogió.** Se compararon palabras, pedazos de palabra, ambos, SVM y Naïve Bayes
complementario con validación cruzada agrupada **solo en los guiones de entrenamiento**.
Palabras + pedazos quedó primero en F1 (0,775 contra 0,709 de solo palabras, con C = 0,3).
Después se miró en validación:

| Modelo (validación, 30 guiones, etiquetas provisionales) | F1 macro | Legítimas mal marcadas | Estafas detectadas | ECE |
|---|---|---|---|---|
| `reglas` | 0,70 | 58 % | 89 % | — |
| `regresion_logistica` | 0,76 | 50 % | 97 % | 0,578 |
| `regresion_calibrada` | 0,87 (0,71–0,94) | 42 % | 100 % | 0,040 |

**Umbral de 60 %.** Debajo de él la app no afirma la etiqueta y pide revisar la llamada. En
los guiones de entrenamiento (C = 1) baja las legítimas mal marcadas de 46 % a 21 %, a
cambio de dejar sin decidir 33 % de las llamadas. Con 80 % bajan a 10 %, pero quedan sin
decidir 59 %. **Es una decisión de diseño que el equipo debe discutir**: se cambia con
`UMBRAL` en `entrenar.py`.

**Resultado con entrenamiento + validación** (validación cruzada por guion, 172 guiones):
legítimas mal marcadas 20 % (33 % sin umbral), legítimas por revisar 28 %, estafas
detectadas 86 % y F1 macro 0,84. **No cumple la meta de 5 %.** C y la temperatura se
escogen con esas mismas predicciones, así que las cifras son algo optimistas. La tabla de
arriba es anterior a los guiones cortos.

**Guiones cortos.** En una llamada real, «Quiero ofrecerle un plan de telefonía móvil» salió
como cobranza con 63 %: había pocos guiones comerciales, y «plan» y «telefonía» aparecían más
en cobranza. Con C y temperatura escogidos dentro de cada pliegue, el efecto de agregarlos es:

| Probado en | | Sin cortos | Con cortos |
|---|---|---|---|
| 114 guiones largos (456 conversaciones) | F1 macro | 0,81 | 0,84 |
| | Legítimas mal marcadas | 22 de 96 | 21 de 96 |
| | Estafas detectadas | 120 de 136 | 118 de 136 |
| 58 guiones cortos | F1 macro | 0,82 | 0,81 |
| | Estafas detectadas | 9 de 11 | 9 de 11 |

Las diferencias son pequeñas para el tamaño de los datos. Los guiones cortos también son
borrador escrito con IA, y se hicieron después de ver ese error, así que esa llamada ya no
sirve como prueba.

## Probar el flujo sin datos reales

```bash
python crear_ejemplo.py
python validar.py --datos datos/ejemplo
python acuerdo.py --datos datos/ejemplo --resultados datos/ejemplo/resultados
python particionar.py --datos datos/ejemplo --congelar
python evaluar.py --datos datos/ejemplo --resultados datos/ejemplo/resultados
```

Usa los 35 guiones de juguete del prototipo y dos anotadores simulados. Ahí las `reglas`
ganan por mucho, porque se escribieron con las mismas palabras que esos guiones: es justo
el sesgo que los datos reales (y los casos difíciles de la guía) tienen que evitar.

## Archivos

| Archivo | Qué hace |
|---|---|
| [`guia_etiquetado.md`](guia_etiquetado.md) | Definición de las 7 categorías, reglas de frontera y cómo escribir guiones |
| `validar.py` | Revisa el formato y cuenta guiones y conversaciones por categoría |
| `generar_variaciones.py` | Variaciones con un modelo de lenguaje (API o pegando a mano) |
| `exportar_etiquetado.py` | Hoja de etiquetado a ciegas por integrante |
| `acuerdo.py` | Kappa de Cohen, desacuerdos y etiquetas finales |
| `particionar.py` | Partición por guion, de solo agregar, con congelamiento de la prueba |
| `evaluar.py` | Entrena las líneas base y reporta las métricas con intervalos |
| `entrenar.py` | Entrena y guarda el modelo que usa la app |
| `rita_clasificador/` | Código compartido: formato de datos, métricas y modelos |
| `crear_ejemplo.py` | Datos de ejemplo para probar el flujo |
