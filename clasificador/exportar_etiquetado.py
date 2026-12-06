"""Prepara la hoja de etiquetado a ciegas de un integrante.

Escribe `datos/etiquetas/<anotador>.csv` con las columnas codigo, texto, etiqueta, dudosa y
notas. No muestra el guion, su categoría ni el id de la conversación (que la delata): solo
un código opaco. Si la hoja ya existe, conserva lo etiquetado y agrega lo nuevo al final.

Reparto:
- Sin opciones: el integrante recibe TODAS las conversaciones (etiquetado doble completo).
- Con --parte k/n y --comunes: recibe primero las conversaciones comunes (las mismas para
  los tres; con ellas se calcula el kappa) y después su parte k de n del resto.
  --comunes prueba usa las del conjunto de prueba, que así quedan con tres etiquetas;
  --comunes N usa N conversaciones elegidas por huella.

Ejemplos:
    python exportar_etiquetado.py --anotador aolivera0
    python exportar_etiquetado.py --anotador jpastranar --parte 2/3 --comunes prueba

Abran el CSV en LibreOffice o Google Sheets (codificación UTF-8, separado por comas), llenen
`etiqueta` (estafa, comercial, cobranza, encuesta, legitima, equivocada, no_identificable o
descartar), `dudosa` (si o vacío) y `notas`, y guárdenlo como CSV con el mismo nombre.
"""

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

from rita_clasificador.datos import DATOS, codigo, escribir_csv, id_de_fila, leer_csv, leer_jsonl, texto_llamante

COLUMNAS = ["codigo", "texto", "etiqueta", "dudosa", "notas"]


def huella(cid: str) -> int:
    return int(hashlib.sha1(cid.encode()).hexdigest(), 16)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--anotador", required=True, help="usuario de GitHub de quien etiqueta")
    ap.add_argument("--datos", type=Path, default=DATOS)
    ap.add_argument("--parte", help="k/n: esta persona recibe la parte k de n del resto")
    ap.add_argument("--comunes", default="0",
                    help="conversaciones que etiquetan todos: un número, o «prueba»")
    args = ap.parse_args()

    conversaciones = leer_jsonl(args.datos / "conversaciones.jsonl")
    if not conversaciones:
        print("No hay conversaciones todavía.", file=sys.stderr)
        return 1

    # Orden estable por huella: las comunes son las mismas para todos.
    ordenadas = sorted(conversaciones, key=lambda c: huella(c["id"]))
    if args.comunes == "prueba":
        ruta_particion = args.datos / "particion.json"
        if not ruta_particion.exists():
            print("No hay particion.json: corran primero particionar.py", file=sys.stderr)
            return 2
        particion = json.loads(ruta_particion.read_text(encoding="utf-8"))["guiones"]
        comunes = [c for c in ordenadas if particion.get(c["guion_id"]) == "prueba"]
    else:
        comunes = ordenadas[: int(args.comunes)]
    ids_comunes = {c["id"] for c in comunes}
    resto = [c for c in ordenadas if c["id"] not in ids_comunes]
    if args.parte:
        k, n = (int(x) for x in args.parte.split("/"))
        if not 1 <= k <= n:
            print("--parte debe ser k/n con 1 <= k <= n", file=sys.stderr)
            return 2
        resto = resto[k - 1::n]  # por turnos sobre el orden por huella: partes iguales

    ruta = args.datos / "etiquetas" / f"{args.anotador}.csv"
    existentes = leer_csv(ruta)
    por_codigo = {codigo(c["id"]): c["id"] for c in conversaciones}
    ya = {id_de_fila(f, por_codigo) for f in existentes}
    for f in existentes:  # hojas viejas, con el id a la vista
        if not f.get("codigo") and f.get("id"):
            f["codigo"] = codigo(f["id"])
            f.setdefault("texto", texto_llamante(next(c for c in conversaciones if c["id"] == f["id"])))

    def hoja(grupo: list[dict], semilla: str) -> list[dict]:
        filas = [{"codigo": codigo(c["id"]), "texto": texto_llamante(c), "etiqueta": "",
                  "dudosa": "", "notas": ""} for c in grupo if c["id"] not in ya]
        # Orden al azar (pero fijo por persona) para que no vengan agrupadas por guion.
        random.Random(f"{args.anotador}-{semilla}").shuffle(filas)
        return filas

    nuevas = hoja(comunes, "comunes") + hoja(resto, "parte")
    escribir_csv(ruta, existentes + nuevas, COLUMNAS)

    pendientes = sum(1 for f in existentes + nuevas if not f.get("etiqueta"))
    print(f"{ruta}: {len(nuevas)} nuevas, {pendientes} por etiquetar. Las primeras "
          f"{len(comunes)} son las comunes con el resto del equipo; las {len(resto)} siguientes, "
          "su parte.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
