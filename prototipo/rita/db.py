"""Base de datos SQLite: una fila por llamada, con los dos formatos acordados en JSON."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

RUTA = Path(os.environ.get("RITA_BD") or Path(__file__).resolve().parent.parent / "rita.db")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS llamadas (
    id TEXT PRIMARY KEY,
    numero TEXT NOT NULL,
    inicio TEXT NOT NULL,
    llamada TEXT NOT NULL,        -- formato Llamada (JSON)
    clasificacion TEXT NOT NULL,  -- formato Clasificación (JSON)
    etiqueta_usuario TEXT         -- corrección del usuario, si la hay
);
CREATE TABLE IF NOT EXISTS marcas (
    digitos TEXT PRIMARY KEY,     -- últimos 10 dígitos: así +57 310… y 310… son el mismo
    numero TEXT NOT NULL,         -- como se vio la primera vez
    marca TEXT NOT NULL CHECK (marca IN ('confiable', 'bloqueado')),
    fecha TEXT NOT NULL,
    colgadas INTEGER NOT NULL DEFAULT 0  -- veces que Rita le colgó por estar bloqueado
);
"""


def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(RUTA)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    return con


def guardar(llamada: dict, clasificacion: dict) -> None:
    with conectar() as con:
        con.execute(
            "INSERT OR REPLACE INTO llamadas (id, numero, inicio, llamada, clasificacion) "
            "VALUES (?, ?, ?, ?, ?)",
            (llamada["id"], llamada["numero"], llamada["inicio"],
             json.dumps(llamada, ensure_ascii=False),
             json.dumps(clasificacion, ensure_ascii=False)),
        )


def actualizar(llamada: dict, clasificacion: dict) -> bool:
    """Cambia una llamada que ya existe. Respeta la corrección del usuario y no revive una borrada."""
    with conectar() as con:
        cur = con.execute("UPDATE llamadas SET llamada = ?, clasificacion = ? WHERE id = ?",
                          (json.dumps(llamada, ensure_ascii=False),
                           json.dumps(clasificacion, ensure_ascii=False), llamada["id"]))
    return cur.rowcount > 0


def cerrar_revisiones_pendientes() -> None:
    """Las que quedaron a medias al apagar el servidor: su audio ya no existe."""
    for f in listar():
        if (f["llamada"].get("revision") or {}).get("estado") == "pendiente":
            f["llamada"]["revision"]["estado"] = "fallo"
            actualizar(f["llamada"], f["clasificacion"])


def _fila(f: sqlite3.Row) -> dict:
    return {
        "llamada": json.loads(f["llamada"]),
        "clasificacion": json.loads(f["clasificacion"]),
        "etiqueta_usuario": f["etiqueta_usuario"],
    }


def listar() -> list[dict]:
    with conectar() as con:
        filas = con.execute("SELECT * FROM llamadas ORDER BY inicio DESC").fetchall()
    return [_fila(f) for f in filas]


def obtener(llamada_id: str) -> dict | None:
    with conectar() as con:
        f = con.execute("SELECT * FROM llamadas WHERE id = ?", (llamada_id,)).fetchone()
    return _fila(f) if f else None


def corregir(llamada_id: str, etiqueta: str | None) -> bool:
    with conectar() as con:
        cur = con.execute("UPDATE llamadas SET etiqueta_usuario = ? WHERE id = ?",
                          (etiqueta, llamada_id))
    return cur.rowcount > 0


def borrar(llamada_id: str) -> bool:
    with conectar() as con:
        cur = con.execute("DELETE FROM llamadas WHERE id = ?", (llamada_id,))
    return cur.rowcount > 0


# ---------- Números que el usuario marcó ----------

def marcar(digitos: str, numero: str, marca: str | None, fecha: str) -> None:
    """Confiar en un número, bloquearlo o (marca None) quitarle la marca."""
    with conectar() as con:
        if marca is None:
            con.execute("DELETE FROM marcas WHERE digitos = ?", (digitos,))
        else:
            con.execute(
                "INSERT INTO marcas (digitos, numero, marca, fecha) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (digitos) DO UPDATE SET marca = excluded.marca, fecha = excluded.fecha",
                (digitos, numero, marca, fecha))


def marcas() -> dict[str, dict]:
    """{dígitos: {marca, fecha, colgadas}}"""
    with conectar() as con:
        filas = con.execute("SELECT * FROM marcas").fetchall()
    return {f["digitos"]: {"marca": f["marca"], "fecha": f["fecha"], "colgadas": f["colgadas"]}
            for f in filas}


def contar_colgada(digitos: str) -> None:
    with conectar() as con:
        con.execute("UPDATE marcas SET colgadas = colgadas + 1 WHERE digitos = ?", (digitos,))
