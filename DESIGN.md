---
name: Rita
description: Asistente que contesta llamadas desconocidas y muestra qué fue cada una y por qué.
colors:
  esmalte: "#0b1230"
  esmalte-2: "#10193d"
  esmalte-3: "#172352"
  filete: "#26315c"
  filete-fuerte: "#3a4676"
  porcelana: "#f5f3ea"
  suave: "#aab1cc"
  tenue: "#8b93b3"
  escarlata: "#e21d2d"
  escarlata-texto: "#ff6b6b"
  ambar: "#ffc20e"
  cobalto: "#2f62f5"
  cobalto-texto: "#7ea2ff"
  violeta: "#7a45f0"
  violeta-texto: "#b99bff"
  verde: "#22b14c"
  verde-texto: "#4fd17a"
  gris-linea: "#8a93b5"
typography:
  display:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "clamp(2.1rem, 6vw, 3.4rem)"
    fontWeight: 700
    lineHeight: 0.95
    letterSpacing: "0.01em"
  title:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.1em"
  body:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "0.85rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.1em"
rounded:
  ficha: "3px"
  control: "4px"
  panel: "8px"
  estacion: "50%"
spacing:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "20px"
  xl: "26px"
components:
  button-primary:
    backgroundColor: "{colors.porcelana}"
    textColor: "{colors.esmalte}"
    typography: "{typography.title}"
    rounded: "{rounded.control}"
    padding: "12px 18px"
    height: "44px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.porcelana}"
    typography: "{typography.title}"
    rounded: "{rounded.control}"
    padding: "12px 18px"
  button-danger:
    backgroundColor: "{colors.escarlata}"
    textColor: "#ffffff"
    rounded: "{rounded.control}"
    padding: "12px 18px"
  input:
    backgroundColor: "{colors.esmalte-2}"
    textColor: "{colors.porcelana}"
    rounded: "{rounded.control}"
    padding: "10px 12px"
    height: "44px"
  chip-linea:
    typography: "{typography.label}"
    rounded: "{rounded.ficha}"
    padding: "5px 9px"
---

# Design System: Rita

## Overview

**Creative North Star: "La red nocturna"**

Rita se ve como un mapa de metro esmaltado en azul medianoche. Cada categoría de llamada es una línea de color y cada llamada es un trayecto: sale de una estación (quién), pasa por otras (entidad, motivo) y llega a su terminal, el veredicto. El usuario lee la pantalla como lee un plano: busca su línea por el color y la sigue.

Es una herramienta de trabajo, no un cartel. El mundo aporta el fondo, las tintas, la letra condensada de señalización y una sola firma: el trayecto con estaciones. La navegación, las pestañas, los campos y los botones son los de siempre. Lo que se descartó: el panel de tarjetas blancas con etiquetas de color, igual a cualquier app de bloqueo.

**Key Characteristics:**
- Fondo oscuro de esmalte, texto porcelana, contraste alto para el proyector y el celular.
- Una tinta por categoría, usada solo para nombrar la categoría.
- Estaciones: círculo porcelana con anillo del fondo; la terminal es más grande y lleva la tinta de su línea.
- Rótulos y títulos en Barlow Condensed mayúscula espaciada; cuerpo en Barlow.
- Paneles con filete fino, sin sombras.

## Colors

Un fondo esmaltado con siete tintas de línea de saturación plena y una porcelana cálida para el texto.

### Primary
- **Porcelana** (#f5f3ea): texto principal, botón primario, estaciones, anillos de foco.

### Neutral
- **Esmalte azul medianoche** (#0b1230): fondo de toda la interfaz.
- **Esmalte claro** (#10193d): campos, bandas de veredicto, hover de filas.
- **Esmalte de selección** (#172352): fila escogida, diagonal de la matriz.
- **Filete** (#26315c) y **filete fuerte** (#3a4676): bordes de paneles, separadores, borde de campos.
- **Porcelana suave** (#aab1cc, 8,6:1) y **tenue** (#8b93b3, 6:1): texto secundario y terciario.

### Tintas de línea (una por categoría)
- **Escarlata** (#e21d2d; texto #ff6b6b): estafa, riesgo alto, acciones de peligro (colgar, bloquear, borrar).
- **Ámbar** (#ffc20e): promoción o comercial, riesgo medio.
- **Cobalto** (#2f62f5; texto #7ea2ff): cobranza.
- **Violeta** (#7a45f0; texto #b99bff): encuesta.
- **Verde** (#22b14c; texto #4fd17a): conocido o legítima, riesgo bajo, número de confianza.
- **Gris de línea** (#8a93b5): equivocada y no identificable.
- **Sin línea**: «por revisar» es una estación hueca con borde punteado; la posible estafa sin confirmar lleva ese borde en escarlata.

### Named Rules
**La regla de una tinta, un trabajo.** Las tintas de línea solo nombran categorías (y el escarlata, además, el peligro). Nada decorativo las usa: ni el botón primario, ni el foco, ni los fondos.

**La regla de la estación hueca.** Cuando Rita no está segura (confianza bajo 60 %), no hay línea: la estación queda hueca y punteada. Nunca se pinta una categoría que el modelo no afirmó.

## Typography

**Display Font:** Barlow Condensed (con Arial Narrow)
**Body Font:** Barlow (con system-ui)

**Character:** Barlow nace de la señalización vial: condensada en mayúscula para letreros y rótulos, normal para leer frases.

### Hierarchy
- **Display** (700, clamp(2.1rem, 6vw, 3.4rem), 0.95, mayúscula): el veredicto, en la tinta de su línea.
- **Title** (700, 1.05rem, 0.1em, mayúscula): títulos de panel y de sección; también botones y pestañas (1rem, 0.08em).
- **Body** (400, 16px, 1.5): datos, transcripción, razones; medida máxima 62–70ch.
- **Label** (700, 0.85rem, 0.1em, mayúscula): rótulos de estación, quién habla, fichas de línea.
- **Cifras**: Barlow Condensed 700 con `tabular-nums` para confianza, porcentajes y métricas.

## Layout

Contenedor de 1240 px con 20 px de margen. Panel de llamadas: lista y detalle en 2:3 desde 900 px, con el detalle fijo al desplazarse; por debajo, una vista a la vez con botón para volver. Pantalla de llamada: conversación y trayecto en 3:2, con el trayecto fijo al lado. Bajo 560 px el trayecto pasa de horizontal a vertical, la ficha de línea baja bajo el nombre y las pestañas caben en una fila. Ritmo de 6, 10, 14, 20 y 26 px; las secciones del detalle se separan 26 px con un filete bajo su título.

## Elevation & Depth

Plano, sin sombras. La profundidad la dan los tonos del esmalte (fondo, campo, selección) y los filetes. El único brillo es el latido del punto de estado mientras Rita escucha.

## Shapes

Rectángulos con radio pequeño: 3 px en fichas, 4 px en controles, 8 px en paneles. Círculos solo para estaciones, el botón del ojo y los puntos de estado. Las líneas del trayecto tienen 6 px de grueso; las de la transcripción, 4 px.

## Components

- **Trayecto**: lista ordenada de estaciones Quién, Entidad, Motivo y, al terminar, Veredicto. Las estaciones con dato son círculos porcelana; las vacías, huecas y punteadas («—» o «No lo dijo»). La línea toma la tinta del veredicto. En la pantalla de llamada se llena en vivo y, al colgar, la línea se dibuja y la terminal se enciende (único movimiento; se apaga con `prefers-reduced-motion`).
- **Veredicto**: banda de borde a borde con una línea superior de 6 px en la tinta, la terminal grande a la izquierda, el título en Display, la razón y la confianza.
- **Fila de llamada**: estación de color, quién llamó, número y hora, ficha de línea. Escogida: fondo de selección, sin barra lateral.
- **Ficha de línea**: rótulo en la tinta llena; hueca y punteada para «por revisar».
- **Transcripción**: turnos como estaciones sobre una línea vertical; Rita con estación hueca, quien llama con estación llena; las palabras que más pesaron se resaltan con la tinta del veredicto.
- **Botones**: primario porcelana lleno con flecha cuando avanza; secundario con filete; peligro escarlata lleno (colgar) o con borde escarlata (bloquear, borrar).
- **Pestañas y navegación**: texto condensado en mayúscula con subrayado porcelana de 3 px en la activa.

## Do's and Don'ts

- Do usar la tinta de la categoría solo en la estación, la ficha, la línea y el título del veredicto.
- Do escribir la categoría siempre en texto: el color nunca va solo.
- Do mantener el contraste: texto secundario en porcelana suave, nunca más oscuro que el tenue.
- Don't usar un color de línea para botones, foco o decoración.
- Don't agregar sombras, degradados ni brillos al esmalte.
- Don't poner barras de color a un lado de una caja redondeada para marcar estado.
