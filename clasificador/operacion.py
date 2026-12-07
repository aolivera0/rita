"""Cifras de la app con el umbral: qué afirma, qué deja por revisar y a cuántos acusa mal.

`evaluar.py` mide sin umbral (la etiqueta más probable). La app no afirma una etiqueta si su
confianza no llega a `UMBRAL`; este script lee las predicciones que guardó `evaluar.py` y da
las cifras como las vive el usuario. No entrena ni vuelve a mirar los datos: sirve también
para la prueba sin gastarla otra vez.

Uso:
    python operacion.py resultados/<carpeta>              # regresion_calibrada
    python operacion.py resultados/<carpeta> --modelo regresion_logistica
Deja operacion.md en la carpeta.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from entrenar import UMBRAL
from rita_clasificador.datos import leer_csv
from rita_clasificador.metricas import wilson


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("carpeta", type=Path)
    ap.add_argument("--modelo", default="regresion_calibrada")
    ap.add_argument("--umbral", type=float, default=UMBRAL)
    args = ap.parse_args()

    filas = leer_csv(args.carpeta / "predicciones" / f"{args.modelo}.csv")
    columnas = [k for k in filas[0] if k.startswith("prob_")]
    if not columnas:
        print(f"{args.modelo} no guardó probabilidades.", file=sys.stderr)
        return 1
    y = np.array([f["real"] for f in filas])
    pred = np.array([f["prediccion"] for f in filas])
    confianza = np.array([max(float(f[c] or 0) for c in columnas) for f in filas])
    decide = confianza >= args.umbral
    legit, estafa, todas = y == "legitima", y == "estafa", np.ones(len(y), dtype=bool)

    def fila(nombre, casos, total):
        a, n = int(casos.sum()), int(total.sum())
        bajo, alto = wilson(a, n)
        return f"| {nombre} | {a / n:.0%} | {a} de {n} | {bajo:.0%}–{alto:.0%} |"

    lineas = [
        f"# {args.modelo} con umbral de {args.umbral:.0%}", "",
        f"Predicciones de `{args.carpeta.name}`. Intervalos de Wilson al 95 %.", "",
        "| Medida | Valor | Casos | IC 95 % |", "|---|---|---|---|",
        fila("Legítimas mal marcadas (afirmadas como otra cosa)", legit & decide & (pred != "legitima"), legit),
        fila("Legítimas mal marcadas sin umbral", legit & (pred != "legitima"), legit),
        fila("Legítimas por revisar", legit & ~decide, legit),
        fila("Estafas detectadas (afirmadas)", estafa & decide & (pred == "estafa"), estafa),
        fila("Estafas por revisar", estafa & ~decide, estafa),
        fila("Llamadas por revisar", ~decide, todas),
        fila("Acierto cuando afirma", decide & (pred == y), decide),
        "", "## Legítimas marcadas como otra cosa", "",
        "| Conversación | Predicción | Confianza | ¿La afirma? |", "|---|---|---|---|",
    ]
    lineas += [f"| {f['id']} | {p} | {c:.0%} | {'sí' if d else 'no, por revisar'} |"
               for f, p, c, d in zip(filas, pred, confianza, decide)
               if f["real"] == "legitima" and p != "legitima"]
    texto = "\n".join(lineas) + "\n"
    (args.carpeta / "operacion.md").write_text(texto, encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
