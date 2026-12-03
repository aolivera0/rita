"""Entrena el clasificador que usa la app y lo guarda en `modelo/`.

- Entrena con los guiones de entrenamiento y validación. Los de PRUEBA quedan fuera, para
  que la evaluación final siga siendo honesta.
- Usa la etiqueta del equipo (`etiquetas_finales.csv`). Mientras una conversación no la
  tenga, usa la categoría con la que se escribió su guion y el modelo queda marcado como
  PROVISIONAL.
- Las métricas son de validación cruzada agrupada por guion: cada predicción la hizo un
  modelo que no vio ese guion. La elección de C y de la temperatura se hace con esas
  mismas predicciones, así que salen un poco optimistas.

La app llama a `cargar_o_entrenar()`: si los datos o el código del modelo cambiaron,
vuelve a entrenar sola al arrancar.

Uso:  python entrenar.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.metrics import confusion_matrix

from rita_clasificador import modelos
from rita_clasificador.datos import CATEGORIAS, DATOS, RAIZ, ErrorDatos, leer_csv, leer_jsonl, texto_llamante
from rita_clasificador.metricas import bootstrap_por_grupo, ece, f1_macro, wilson

RUTA_MODELO = RAIZ / "modelo" / "clasificador.joblib"

# Por debajo de esta confianza la app no afirma la etiqueta: pide revisar la llamada.
# Se escogió mirando solo los guiones de entrenamiento (ver README, «El modelo de la app»).
UMBRAL = 0.6


def _huella(datos: Path) -> str:
    h = hashlib.sha256(sklearn.__version__.encode())
    rutas = [datos / n for n in ("guiones.jsonl", "conversaciones.jsonl", "etiquetas_finales.csv", "particion.json")]
    for ruta in rutas + [Path(modelos.__file__), Path(__file__)]:
        h.update(ruta.name.encode() + (ruta.read_bytes() if ruta.exists() else b"-"))
    return h.hexdigest()


def cargar_ejemplos(datos: Path = DATOS) -> tuple[list[dict], int]:
    """Conversaciones de entrenamiento y validación, y cuántas tienen etiqueta del equipo."""
    ruta = datos / "particion.json"
    if not ruta.exists():
        raise ErrorDatos("No hay particion.json: corran primero particionar.py")
    particion = json.loads(ruta.read_text(encoding="utf-8"))["guiones"]
    categoria = {g["guion_id"]: g["categoria"] for g in leer_jsonl(datos / "guiones.jsonl")}
    finales = {f["id"]: f["etiqueta"] for f in leer_csv(datos / "etiquetas_finales.csv")}
    filas, del_equipo = [], 0
    for c in leer_jsonl(datos / "conversaciones.jsonl"):
        if particion.get(c["guion_id"]) not in ("entrenamiento", "validacion"):
            continue
        etiqueta = finales.get(c["id"], categoria[c["guion_id"]])
        if etiqueta not in CATEGORIAS:  # descartada por el equipo
            continue
        del_equipo += c["id"] in finales
        filas.append({"texto": texto_llamante(c), "etiqueta": etiqueta, "guion_id": c["guion_id"]})
    if not filas:
        raise ErrorDatos("No hay conversaciones para entrenar")
    return filas, del_equipo


def _metricas(modelo, y, grupos, del_equipo: int) -> dict:
    y, grupos = np.array(y), np.array(grupos)
    probs = modelo.fuera_de_muestra
    clases = modelo.modelo.classes_
    pred, confianza = clases[probs.argmax(axis=1)], probs.max(axis=1)
    legit, estafa, decide = y == "legitima", y == "estafa", confianza >= UMBRAL

    def tasa(casos, total):
        return {"valor": round(int(casos.sum()) / int(total.sum()), 4), "casos": int(casos.sum()),
                "de": int(total.sum()), "ic95": [round(v, 3) for v in wilson(int(casos.sum()), int(total.sum()))]}

    etiquetas = [c for c in CATEGORIAS if c in set(clases)]
    return {
        "provisional": del_equipo < len(y),
        "con_etiqueta_del_equipo": del_equipo,
        "ejemplos": len(y),
        "guiones": len(set(grupos)),
        "umbral": UMBRAL,
        "C": modelo.c_elegido,
        "temperatura": round(modelo.temperatura, 3),
        "f1_macro": round(f1_macro(y, pred), 3),
        "f1_macro_ic95": [round(v, 3) for v in bootstrap_por_grupo(y, pred, grupos, etiquetas)],
        "exactitud": round(float((y == pred).mean()), 3),
        "ece": round(ece(y, probs, list(clases)), 3),
        "legitimas_mal_marcadas_sin_umbral": tasa(legit & (pred != "legitima"), legit),
        "legitimas_mal_marcadas": tasa(legit & decide & (pred != "legitima"), legit),
        "legitimas_por_revisar": tasa(legit & ~decide, legit),
        "estafas_detectadas": tasa(estafa & decide & (pred == "estafa"), estafa),
        "estafas_por_revisar": tasa(estafa & ~decide, estafa),
        "por_revisar": tasa(~decide, np.ones(len(y), dtype=bool)),
        "acierto_cuando_decide": tasa(decide & (pred == y), decide),
        "categorias": etiquetas,
        "matriz_confusion": confusion_matrix(y, pred, labels=etiquetas).tolist(),
    }


def entrenar(datos: Path = DATOS) -> dict:
    filas, del_equipo = cargar_ejemplos(datos)
    y, grupos = [f["etiqueta"] for f in filas], [f["guion_id"] for f in filas]
    modelo = modelos.RegresionCalibrada().fit([f["texto"] for f in filas], y, grupos)
    metricas = _metricas(modelo, y, grupos, del_equipo)
    return {"huella": _huella(datos), "entrenado": datetime.now().isoformat(timespec="seconds"),
            "nombre": modelo.nombre + ("-provisional" if metricas["provisional"] else ""),
            "modelo": modelo, "metricas": metricas, "umbral": UMBRAL}


def cargar_o_entrenar(datos: Path = DATOS, ruta: Path = RUTA_MODELO) -> dict:
    """El modelo guardado si sigue al día con los datos; si no, entrena y lo guarda.

    El archivo se genera en esta máquina y está fuera de git (joblib ejecuta código al
    cargar: no abran uno que no hayan generado ustedes).
    """
    if ruta.exists():
        try:
            paquete = joblib.load(ruta)
            if paquete["huella"] == _huella(datos):
                return paquete
        except Exception as e:  # noqa: BLE001 - archivo dañado o de otra versión: se reentrena
            print(f"[clasificador] no se pudo leer {ruta.name} ({e}); se entrena de nuevo")
    paquete = entrenar(datos)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(paquete, ruta)
    return paquete


def main() -> int:
    try:
        paquete = entrenar()
    except ErrorDatos as e:
        print(e, file=sys.stderr)
        return 1
    RUTA_MODELO.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(paquete, RUTA_MODELO)
    m = paquete["metricas"]
    print(f"{paquete['nombre']}: {m['ejemplos']} conversaciones de {m['guiones']} guiones, "
          f"{m['con_etiqueta_del_equipo']} con etiqueta del equipo. C={m['C']}, T={m['temperatura']}")
    print(f"F1 macro {m['f1_macro']} {m['f1_macro_ic95']}  ECE {m['ece']}")
    for k in ("legitimas_mal_marcadas_sin_umbral", "legitimas_mal_marcadas", "legitimas_por_revisar",
              "estafas_detectadas", "estafas_por_revisar", "por_revisar", "acierto_cuando_decide"):
        t = m[k]
        print(f"  {k:<36} {t['valor']:.0%}  ({t['casos']} de {t['de']}, IC {t['ic95'][0]:.0%}–{t['ic95'][1]:.0%})")
    print(f"Guardado en {RUTA_MODELO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
