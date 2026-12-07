# Rita · prototipo

Primer prototipo funcionando de punta a punta, todo **local, gratuito y en CPU** (no
necesita GPU ni cuentas):

1. **Llamada desde el navegador.** Hablas por el micrófono como si fueras quien llama
   (o escribes, si no hay micrófono). Un detector de voz en el navegador corta cada frase
   cuando te quedas callado.
2. **Voz a texto** con [faster-whisper](https://github.com/SYSTRAN/faster-whisper).
3. **Agente** que pregunta nombre, entidad y motivo. Por defecto es el *formulario*
   (la línea base de la propuesta, con reglas). Si se configura una API de modelo de
   lenguaje, usa el *agente LLM*.
4. **Texto a voz** con [Piper](https://github.com/rhasspy/piper): Rita contesta en voz alta.
5. **Al colgar**, el clasificador del Frente 1 (regresión logística calibrada) da la
   etiqueta, la confianza, las probabilidades, las pistas de sí o no y las palabras que
   más pesaron (resaltadas en la transcripción). Si la confianza no
   llega a 60 %, Rita no afirma la etiqueta y deja la llamada «por revisar».
6. **Panel** para celular: llamadas, detalle con transcripción, corrección de etiqueta,
   borrado de registros, lista de números con su riesgo, exportación a CSV, métricas
   del modelo y una caja para clasificar cualquier texto. Un botón con forma de ojo oculta
   los números (deja ver los dos últimos dígitos) para mostrar la pantalla sin exponer a
   nadie; el navegador recuerda la elección.
7. **Confiar o bloquear un número** desde el detalle de una llamada. A uno de confianza Rita
   no le contesta, como a los contactos. A uno bloqueado le contesta, le dice «Este número
   está bloqueado, así que no puedo pasar su mensaje» y cuelga, sin guardar la llamada; la
   pestaña Números cuenta cuántas veces le colgó. Vale para el celular y para la llamada de
   prueba del navegador.

Los datos que pasan entre piezas usan los dos formatos acordados en el README del
proyecto (*Llamada* y *Clasificación*).

## Cómo correrlo

Requisitos: el repositorio completo (la app usa `clasificador/`), Python 3.10–3.12, `ffmpeg` y unos 2 GB libres. Con [uv](https://docs.astral.sh/uv/):

```bash
cd prototipo
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Sin uv, `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` también
sirve. Luego se descargan los modelos (una sola vez) y, si quieren, se siembran llamadas
de ejemplo:

```bash
.venv/bin/python descargar_modelos.py
```

```bash
.venv/bin/python sembrar_demo.py
```

Y se arranca el servidor:

```bash
.venv/bin/uvicorn rita.servidor:app --port 8000
```

Abran <http://localhost:8000> en Chrome o Firefox y den permiso al micrófono. El panel
está en <http://localhost:8000/panel>.

Para la demostración: usen audífonos, para que el micrófono no capte la voz de Rita, y
hablen frases completas con una pausa al final. Si el salón tiene mucho ruido, el campo
de texto de abajo hace lo mismo sin micrófono.

## Llamadas reales del celular (Bluetooth)

El PC hace de manos libres, como el de un carro: Rita ve la llamada, la contesta y conversa
por ella. No hay que desviar llamadas ni pagar telefonía, el audio no pasa por ningún
servicio externo y solo se contestan los números desconocidos.

Requisitos: Linux con Bluetooth, PipeWire 1.4 o superior y WirePlumber (Debian 13, Fedora 42
o posteriores). No hay que instalar nada más. Para saber si el PC sirve:

```bash
busctl --user tree org.pipewire.Telephony
```

**Primera vez**

1. Emparejen el celular con el PC desde los ajustes de Bluetooth del sistema.
2. En el celular, en los ajustes de ese Bluetooth, dejen activo **Llamadas** y quiten
   **Audio multimedia**. Si aceptan compartir contactos, no importa: Rita no los descarga.
3. Opcional: copien `contactos.ejemplo.txt` como `contactos.txt` (queda fuera de git) con los
   números que Rita no debe contestar. Los que el celular ya identifica con un nombre tampoco
   los contesta, ni los que se marquen como de confianza en el panel.

**Cada vez**

```bash
RITA_TELEFONIA=1 .venv/bin/uvicorn rita.servidor:app --port 8000
```

La página de llamada muestra «Esperando llamadas desconocidas». Cuando entra una, Rita deja
timbrar 4 s por si quieren contestar ustedes; si no, contesta, y la conversación se ve en
vivo con un botón para colgar. Al final queda clasificada en el panel con el número real y
sale un aviso de escritorio con el veredicto, quién era y el motivo (sin el número; urgente si
es estafa). Necesita `notify-send`; `RITA_AVISOS=0` los apaga.
Para la demostración, `RITA_ESCUCHAR=1` hace que los dos lados suenen en los parlantes
(prueben antes que no se oiga doble ni haga eco).

| Variable | Por defecto | Para qué |
|---|---|---|
| `RITA_TELEFONIA` | (apagada) | `1` para contestar el celular |
| `RITA_ESPERA` | `4` | Segundos que deja timbrar |
| `RITA_SILENCIO` | `0.8` | Segundos de silencio para dar por terminada una frase |
| `RITA_ESCUCHAR` | `0` | `1` para oír la llamada en los parlantes |
| `RITA_GRABAR` | `0` | `1` guarda el audio de cada frase en `grabaciones/` (Rita lo avisa en el saludo) |
| `RITA_CONTACTOS` | `contactos.txt` | Archivo de números conocidos |
| `RITA_AVISOS` | `1` | `0` para no mostrar avisos de escritorio al colgar |

**Qué tener en cuenta**

- Mientras el celular esté conectado, también las llamadas que ustedes contesten pueden sonar
  por el PC. Usen un celular secundario para probar.
- El celular debe estar cerca del PC. No cubre llamadas de WhatsApp.
- Rita no contesta si ya hay otra llamada, y cuelga si no logra aislar el audio, para que
  quien llama no oiga el micrófono de la sala. Entre contestar y aislarlo puede pasar una
  fracción de segundo.
- Rita no oye mientras habla o piensa: no se le puede interrumpir.
- Corta a los 3 minutos, o si nadie habla.

**Transcripción por teléfono.** Se midió con 60 frases cortas de prueba (dos voces sintéticas), como
«Con Lina» o «Entrevista con la jefe», y audio de teléfono simulado. El error de palabras:

| | Antes: `base` | Ahora: `small`, 15 s, con contexto |
|---|---|---|
| Banda ancha, poco ruido | 31 % | 21 % |
| Banda angosta, mucho ruido | 53 % | 27 % |
| Tiempo por frase | 0,68 s | 0,87 s |

El contexto de esta medición no tenía nombres de la prueba. El que usa la app agrega nombres y entidades
comunes: con nombres de la lista acierta 14 de 20 en vez de 11, y con los demás queda igual (10 de 20).
Son voces sintéticas: para medir con llamadas reales, usen `RITA_GRABAR=1` con el
consentimiento de quien llama y llenen la última columna de `frases.tsv` con lo que se dijo.

Con las primeras llamadas reales aparecieron otros dos problemas. El Bluetooth a veces mete
silencios de 50–80 ms en mitad de la voz, que `quitar_cortes` quita (la llamada guarda cuántos
hubo en `cortes_audio`). Y la voz llega en banda angosta (hasta unos 3,5 kHz), que es lo que
Whisper peor entiende: si no está seguro del motivo (confianza menor que −0,6), Rita pide
repetirlo una vez. Esa confianza no siempre avisa: también hay errores con −0,35.

**Con llamadas reales.** 9 frases de 3 llamadas grabadas con `RITA_GRABAR=1` (34 palabras;
entre corchetes, intervalo de 95 % por remuestreo de frases):

| | `small` (en vivo) | turbo (al colgar) |
|---|---|---|
| Error de palabras | 44 % [26–61 %] | 18 % [3–32 %] |
| Frases exactas | 2 de 9 | 5 de 9 |
| Nombres exactos | 2 de 3 | 3 de 3 |
| Entidades exactas | 0 de 3 | 0 de 3 |

Turbo acierta los nombres y casi todo el motivo, pero ninguno de los dos acierta las empresas:
una marca poco conocida sale como «contacto» o «contactos» y «Movistar» como «Bancolombia» (`small`, copiado
de la lista) o «Monistar» (turbo). Lo que Rita entendió en esas llamadas, con el código de
entonces, tenía 53 % de error. Son muy pocas frases: hace falta
grabar más llamadas, de personas distintas, para una cifra que valga.

**Revisión al colgar.** Whisper large-v3-turbo se equivoca menos, pero es muy lento para
conversar, así que se usa al colgar, en segundo plano: vuelve a transcribir cada frase y
corrige la transcripción, los datos y la clasificación. El panel muestra lo que Rita había
entendido en vivo. En las mismas 60 frases, con banda angosta y mucho ruido:

| | `small` (en vivo) | turbo (al colgar) |
|---|---|---|
| Error de palabras | 27 % | 19 % |
| Frases exactas | 26 de 60 | 33 de 60 |
| Tiempo por frase | 0,9 s | ≈ 4 s |

```bash
.venv/bin/python descargar_modelos.py --revision   # 814 MB; sin esto, no se revisa
```

**Datos dudosos.** El panel marca «dudoso» el nombre, la entidad o el motivo que salió de una
frase que Whisper no entendió con seguridad, para que quien revisa no se fíe de él. Una frase es
dudosa si su confianza es menor que −0,5 o si Whisper escribió un nombre de la lista de ayuda
que no aparece al volver a transcribirla sin la lista: con audio malo tiende a copiar el primer
ejemplo, como «De Bancolombia» cuando dijeron «De Movistar». Esa segunda transcripción cuesta
cerca de 1 s con `small`, así que en vivo solo se mira la confianza y la copia se busca en la
revisión al colgar. Medido con `small` en 62 frases (56 sintéticas y 6 de llamadas reales; 30
mal entendidas, 3 de ellas copias de la lista):

| | Mal entendidas marcadas | Copias marcadas | Bien entendidas marcadas |
|---|---|---|---|
| Solo confianza (en vivo) | 13 de 30 | 2 de 3 | 2 de 32 |
| Confianza y copia (al colgar) | 14 de 30 | 3 de 3 | 2 de 32 |

Las copias son raras: la lista ayuda más de lo que confunde, así que se dejó. La marca avisa de
menos de la mitad de los errores, porque Whisper también se equivoca muy seguro.

El audio de la llamada queda en memoria hasta que termina la revisión y no se guarda en disco.
La revisión espera si hay otra llamada y usa unos 1,5 GB de memoria mientras corre. Con el
agente LLM se corrigen la transcripción y la clasificación, pero no los datos.

**Probar sin celular.** Simula el celular en D-Bus y el audio en PipeWire (8 kHz, con ruido):

```bash
.venv/bin/python pruebas/probar_telefonia.py
```

Cubre una estafa completa, dos contactos conocidos, el usuario que contesta primero, quien
llama que cuelga a la mitad con número oculto, la llamada silenciosa y los números marcados
en el panel (uno de confianza y uno bloqueado). Necesita
`python3-dbus` y `python3-gi` del sistema.

## Configuración (variables de entorno)

| Variable | Por defecto | Para qué |
|---|---|---|
| `RITA_BD` | `rita.db` | Otro archivo de base de datos |
| `RITA_USUARIO` | `Ángel` | Nombre del usuario al que Rita representa |
| `RITA_REVISION` | `modelos/whisper/large-v3-turbo-int8` | Modelo que revisa al colgar; `0` la apaga |
| `WHISPER_MODEL` | `small` | `base` es ~0,2 s más rápido, pero se equivoca más o menos el doble |
| `PIPER_VOICE` | `es_MX-claude-high` | Otra voz de Piper (hay que descargarla con `descargar_modelos.py`) |
| `LLM_API_KEY` | (vacía) | Si se define, usa el agente LLM en vez del formulario |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | Cualquier API compatible con OpenAI |
| `LLM_MODEL` | `llama-3.1-8b-instant` | Revisen el nombre vigente en su proveedor |

El agente LLM no se ha probado con una clave real. Si la API falla, responde el
formulario, así que la llamada no se cae.

## Cifras medidas en un portátil de 4 núcleos sin GPU

| Paso | Tiempo |
|---|---|
| Voz a texto (Whisper small con ventana de 15 s, frase corta) | 0,8–1,0 s |
| Agente formulario | < 1 ms |
| Texto a voz (Piper) | 0,05–0,6 s |
| **Total desde que quien llama termina de hablar** | **≈ 1,0–1,6 s** más ~0,9 s que espera el detector de voz para confirmar el silencio |

## Qué es de juguete y qué falta

- **El clasificador** usa los datos de [`clasificador/`](../clasificador/) con las etiquetas
  del equipo (172 guiones de entrenamiento y validación; los de prueba quedan fuera). Si
  cambian los datos, se reentrena solo al arrancar (~30 s). En la prueba final marca mal 23 %
  de las legítimas ([detalle](../clasificador/#evaluación-final)).
- **Kev no está.** Necesita GPU; se prueba aparte en Colab o Kaggle y se conecta con una
  función que devuelva el mismo formato *Clasificación*.
- **Las pistas son reglas** (expresiones regulares), no preguntas a Kev. Las palabras
  resaltadas sí salen del modelo: se quita cada palabra, una a la vez, y se mide cuánto
  baja el logit de la etiqueta (~20 ms por llamada). Las llamadas guardadas antes de este
  cambio no tienen resaltado.
- **La telefonía por Bluetooth** se probó con un celular simulado y con cuatro llamadas
  reales. Quien llama espera 1,9 s de mediana (12 turnos, máximo 2,2 s) entre que se calla y
  Rita tiene lista la respuesta: más que la meta de 1,5 s.
- **No hay voz clonada** (descartada por ahora).
- **El detector de voz es simple** (energía con umbral adaptativo): con ruido de fondo
  fuerte puede cortar mal.

## Estructura

```
prototipo/
├── rita/
│   ├── servidor.py          # API FastAPI y páginas
│   ├── agente.py            # agente formulario y agente LLM
│   ├── voz.py               # Whisper y Piper
│   ├── sesion.py            # una llamada en curso, del navegador o del celular
│   ├── revision.py          # segunda transcripción, al colgar
│   ├── telefonia.py         # vigila el celular, contesta y cuelga (D-Bus)
│   ├── avisos.py            # aviso de escritorio al colgar (notify-send)
│   ├── telefono_audio.py    # audio de la llamada y detector de voz (PipeWire, Silero)
│   ├── clasificador.py      # carga el modelo de ../clasificador y agrega las pistas
│   ├── datos_sinteticos.py  # guiones de juguete (solo para sembrar_demo.py)
│   └── db.py                # SQLite: llamadas y números marcados
├── pruebas/                 # telefonía con un celular simulado; prueba por voz y Whisper
├── web/                     # llamada.html, panel.html, estilos.css
├── descargar_modelos.py
├── sembrar_demo.py
└── requirements.txt
```

Cada frente puede seguir desde aquí: el Frente 1 trabaja en `../clasificador/`,
el Frente 2 `agente.py` y `voz.py` (y el detector de voz de `llamada.html`), y el Frente 3
`servidor.py`, `db.py` y `panel.html`.
