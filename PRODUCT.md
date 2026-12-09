# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Quien recibe llamadas.** Una persona en Colombia que deja que Rita conteste los números
  desconocidos de su celular y después revisa, casi siempre desde el celular, qué fue cada
  llamada: quién llamó, de qué entidad, para qué y si era una estafa.
- **El jurado del curso.** En la sustentación del 9 de diciembre de 2026 ve la demo en vivo
  en un proyector (una llamada real al celular, contestada por Rita) y un video de respaldo.

Las dos audiencias pesan lo mismo: la interfaz tiene que servir en el día a día y leerse bien
en la demo.

## Product Purpose

Rita es una asistente que contesta por el usuario las llamadas de números desconocidos. Se
presenta como asistente automática, avisa que la llamada se transcribe, pregunta quién
habla, de qué entidad y para qué, y al colgar clasifica la llamada en siete categorías
(estafa, comercial, cobranza, encuesta, legítima, equivocada, no identificable) con una
confianza calibrada. El éxito es que el usuario no pierda llamadas reales y no tenga que
atender estafas ni spam.

## Positioning

Rita no bloquea por listas: conversa con quien llama y decide por lo que dijo. Muestra por
qué decidió (las palabras que más pesaron, las pistas de sí o no) y no afirma una etiqueta
cuando su confianza es menor de 60 %: la deja «por revisar». Todo corre en un portátil, sin
GPU ni servicios pagos.

## Operating Context

- El celular se empareja por Bluetooth con el portátil como si fuera un manos libres; Rita
  contesta tras unos segundos si el usuario no lo hace.
- Dos pantallas web servidas por FastAPI: la **pantalla de llamada** (`/`), que muestra la
  llamada en vivo del celular y permite hacer llamadas de prueba desde el navegador con el
  micrófono o escribiendo; y el **panel** (`/panel`), pensado para el celular, con la lista
  de llamadas, el detalle (veredicto, datos, pistas, probabilidades, transcripción con
  palabras resaltadas, corrección de etiqueta, confiar o bloquear el número), la lista de
  números con su riesgo, las métricas del modelo y una caja para clasificar un texto.
- Al colgar sale un aviso de escritorio con el veredicto.
- En la demo, el panel se proyecta con una base de datos aparte y los números ocultos con
  el botón del ojo.

## Capabilities and Constraints

- HTML, CSS y JavaScript sin framework ni paso de compilación (`prototipo/web/`), servidos
  por el mismo servidor de Python. Lógica compartida de presentación en `veredicto.js`.
- Español de Colombia en toda la interfaz.
- La interfaz no puede afirmar una etiqueta por debajo del umbral: muestra «por revisar».
- Las pistas de sí o no son reglas, no la decisión del modelo; el resaltado sí sale del modelo.
- Los números de teléfono son privados: se pueden ocultar dejando los dos últimos dígitos.
- Plazo: el rediseño debe estar listo antes de la sustentación del 9 de diciembre de 2026,
  con tiempo para volver a ensayar la demo y grabar el video.

## Evidence on Hand

- Resultados de la prueba final congelada (118 conversaciones): F1 0,863 con el texto del
  guion y 0,758 con lo que entiende Whisper; 23 % de legítimas mal marcadas con el umbral;
  94 % de estafas detectadas. Detalle en `clasificador/README.md`.
- Llamadas de ejemplo con números inventados (`prototipo/sembrar_demo.py`).
- No hay usuarios reales, testimonios ni logotipo: no se deben inventar.

## Product Principles

1. **Proteger sin hacer perder llamadas reales.** Marcar mal a una persona legítima es el
   error más caro; la interfaz trata la duda con honestidad.
2. **Mostrar el porqué.** Cada veredicto viene con lo que lo sostiene y con su confianza.
3. **El usuario tiene la última palabra.** Puede corregir la etiqueta, confiar o bloquear un
   número y borrar registros.
4. **Privado por defecto.** Lo que dijo quien llama y su número no salen del equipo.

## Accessibility & Inclusion

Se lee en un celular a una mano y en un proyector a varios metros: texto grande y contraste
alto, y la etiqueta nunca se comunica solo con color.
