"""Exporta las conversaciones de VALIDACIÓN para probar Kev en Colab.

Escribe kev/validacion.jsonl con el id y los turnos de quien llama, sin la etiqueta: Kev
no la necesita y así el cuaderno no puede usarla por error. Son las mismas conversaciones
que mide `evaluar.py` en validación (sin las descartadas).

La prueba no se exporta: está congelada y ya se usó.

Uso, desde clasificador/:
    python kev/exportar.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from rita_clasificador.datos import DATOS, cargar_dataset, escribir_jsonl, leer_jsonl  # noqa: E402

SALIDA = Path(__file__).resolve().parent / "validacion.jsonl"


def main() -> int:
    validacion = {f["id"] for f in cargar_dataset(DATOS) if f["conjunto"] == "validacion"}
    filas = [{"id": c["id"], "turnos": [t.strip() for t in c["turnos"] if t.strip()]}
             for c in leer_jsonl(DATOS / "conversaciones.jsonl") if c["id"] in validacion]
    escribir_jsonl(SALIDA, filas)
    print(f"{len(filas)} conversaciones de validación en {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
