# Etiquetado a ciegas: qué hace cada uno

Cada integrante tiene su hoja en `datos/etiquetas/`:

| Quién | Hoja | Conversaciones |
|---|---|---|
| Angel (aolivera0) | [`aolivera0.csv`](datos/etiquetas/aolivera0.csv) | 290 |
| Juan Felipe (jpastranar) | [`jpastranar.csv`](datos/etiquetas/jpastranar.csv) | 289 |
| Diego (dromeroo) | [`dromeroo.csv`](datos/etiquetas/dromeroo.csv) | 289 |

**Las primeras 118 filas son las mismas para los tres**, en otro orden: son las conversaciones
del conjunto de prueba. Con ellas se mide el kappa y quedan con tres etiquetas, así que son
las que más importan: **etiquétenlas primero, todas**. Las demás filas son la parte de cada
uno del resto de los datos (sirven para entrenar); hagan las que alcancen. Las conversaciones
son cortas (unas 25 palabras en la mitad de los casos): las 118 toman cerca de una hora.

## Pasos

1. **Lean la [guía de etiquetado](guia_etiquetado.md)**: las siete categorías y las reglas de
   frontera. Es lo que vamos a defender si el jurado pregunta cómo decidimos.
2. **Abran solo su hoja.** Para que sea a ciegas:
   - no abran las hojas de los otros hasta que todos terminen;
   - no abran `guiones.jsonl` ni `conversaciones.jsonl`, que tienen la categoría con la que se
     escribió cada conversación;
   - no hablen de casos concretos hasta el final (las dudas generales sobre la guía, sí).
3. **Llenen tres columnas** (no cambien `codigo` ni `texto`):
   - `etiqueta`: una de `estafa`, `comercial`, `cobranza`, `encuesta`, `legitima`,
     `equivocada`, `no_identificable`, o `descartar` si la conversación está rota o no tiene
     sentido. Sin tildes, en minúscula.
   - `dudosa`: `si` si dudaron entre dos categorías; si no, vacío.
   - `notas`: por qué dudaron, en pocas palabras (opcional).
4. **Guarden como CSV**, con el mismo nombre, codificación UTF-8 y separado por comas.
   - Google Sheets: Archivo › Importar › Subir, y al terminar Archivo › Descargar › CSV.
   - LibreOffice: al abrir, «Unicode (UTF-8)» y separador «Coma»; al guardar, «Mantener el
     formato actual».
   - Excel en español suele guardar con punto y coma y daña las tildes: mejor no usarlo.
5. **Súbanla al repositorio con su propio usuario de GitHub**, en una rama y con un PR:

   ```bash
   git checkout main && git pull
   git checkout -b etiquetas-<su-usuario>
   git add clasificador/datos/etiquetas/<su-usuario>.csv
   git commit -m "Etiquetas de <su-usuario>"
   git push -u origin etiquetas-<su-usuario>
   ```

   Sin git: en GitHub, abran su hoja en la rama `main`, botón de lápiz o «Upload files» en
   la carpeta `clasificador/datos/etiquetas/`, y elijan «Create a new branch and start a pull
   request». Así el aporte queda a su nombre.

Si suben la hoja a medias, no pasa nada: se puede seguir llenando y volver a subir.

## Después (Angel)

```bash
python validar.py        # revisa que las etiquetas estén bien escritas
python acuerdo.py        # kappa por par, desacuerdos y etiquetas finales
```

`acuerdo.py` deja en `datos/desacuerdos.csv` las conversaciones en las que no coincidieron
(con el código, no con la categoría del guion). Las discutimos entre los tres, anotamos la
decisión en `datos/resoluciones.csv` (`codigo,etiqueta,razon`) y volvemos a correrlo.

Para los 16 desacuerdos de esta ronda, `resoluciones.csv` ya trae una columna `sugerida` con
una propuesta y su razón según la guía. Si los tres están de acuerdo, se copia en `etiqueta`;
si no, se escribe la que decidan y se cambia la razón. Mientras `etiqueta` esté vacía, la
conversación no entra al entrenamiento ni a la evaluación. Las marcadas «PARA DISCUTIR» son
las que más vale la pena hablar. Luego
se reentrena, se congela la prueba y se hace la evaluación final.
