"""Servidor del prototipo de Rita (FastAPI).

Correr con:  .venv/bin/uvicorn rita.servidor:app --port 8000
"""

from __future__ import annotations

import base64
import csv
import io
import os
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from . import db, revision, voz
from .clasificador import NOMBRES_PISTA, Clasificador
from .datos_sinteticos import CATEGORIAS, NOMBRES_CATEGORIA
from .sesion import Sesion, borrar_grabacion, hablar
from .telefonia import BLOQUEADO, Telefonia, digitos, marca

ESTATICO = Path(__file__).resolve().parent.parent / "web"
USUARIO = os.environ.get("RITA_USUARIO", "Ángel")

app = FastAPI(title="Rita · prototipo")
clasificador = Clasificador()
sesiones: dict[str, Sesion] = {}
telefonia: Telefonia | None = None
revisor: revision.Revisor | None = None

RIESGO = {"estafa": 3, "cobranza": 2, "comercial": 2, "encuesta": 1,
          "no_identificable": 1, "equivocada": 0, "legitima": 0,
          # Sin confianza suficiente no se acusa a nadie: una posible estafa queda en medio.
          "revisar_estafa": 2, "revisar": 1}


def _hay_llamada() -> bool:
    # Una llamada del navegador sin turnos en 30 s quedó abandonada (cerraron la página).
    return bool(telefonia and telefonia.sesion) or any(
        time.time() - s.ultimo_turno < 30 for s in list(sesiones.values()))


@app.on_event("startup")
def _precargar() -> None:
    global telefonia, revisor
    voz.precargar()
    db.cerrar_revisiones_pendientes()
    if revision.disponible():
        revisor = revision.Revisor(clasificador, _hay_llamada)
    if os.environ.get("RITA_TELEFONIA") == "1":
        telefonia = Telefonia(clasificador, USUARIO, revisor=revisor)
        telefonia.iniciar()


@app.on_event("shutdown")
def _cerrar() -> None:
    if telefonia:
        telefonia.detener()  # cuelga y quita los dispositivos de audio virtuales


# ---------- Llamada en curso ----------

class NuevaLlamada(BaseModel):
    numero: str


def _b64(wav: bytes) -> str:
    return base64.b64encode(wav).decode()


@app.post("/api/llamadas")
def iniciar(datos: NuevaLlamada) -> dict:
    # Igual que en el celular: no contesta a quien es de confianza y cuelga a los bloqueados.
    m = marca(datos.numero)
    if m == "confiable":
        return {"marca": m}
    if m == "bloqueado":
        texto = BLOQUEADO.format(usuario=USUARIO)
        audio, _ = hablar(texto)
        db.contar_colgada(digitos(datos.numero))
        return {"marca": m, "respuesta": texto, "audio": _b64(audio)}
    s = Sesion(datos.numero, USUARIO)
    sesiones[s.id] = s
    audio, tts_ms = hablar(s.saludo)
    return {"id": s.id, "respuesta": s.saludo, "audio": _b64(audio), "agente": s.agente.tipo,
            "tiempos_ms": {"tts": tts_ms}}


@app.post("/api/llamadas/{llamada_id}/turno")
def turno(llamada_id: str, audio: UploadFile | None = File(None),
          texto: str | None = Form(None)) -> dict:
    s = sesiones.get(llamada_id)
    if not s:
        raise HTTPException(404, "La llamada no existe o ya terminó")
    r = s.turno(audio=audio.file.read() if audio is not None else None, texto=texto)
    return {**r, "audio": _b64(r["audio"])}


@app.post("/api/llamadas/{llamada_id}/colgar")
def colgar(llamada_id: str) -> dict:
    s = sesiones.pop(llamada_id, None)
    if not s:
        raise HTTPException(404, "La llamada no existe o ya terminó")
    return s.cerrar(clasificador, revisor)


# ---------- Teléfono ----------

@app.get("/api/telefonia")
def estado_telefonia() -> dict:
    return telefonia.resumen() if telefonia else {"activa": False}


@app.post("/api/telefonia/colgar")
def colgar_telefono() -> dict:
    if not telefonia or not telefonia.colgar():
        raise HTTPException(409, "Rita no está en una llamada")
    return {"ok": True}


# ---------- Panel ----------

def _etiqueta(fila: dict) -> str:
    if fila["etiqueta_usuario"]:
        return fila["etiqueta_usuario"]
    c = fila["clasificacion"]
    if c.get("revisar"):
        return "revisar_estafa" if c["etiqueta"] == "estafa" else "revisar"
    return c["etiqueta"]


def _con_marca(filas: list[dict]) -> list[dict]:
    marcas = db.marcas()
    for f in filas:
        f["marca"] = (marcas.get(digitos(f["llamada"]["numero"])) or {}).get("marca")
    return filas


@app.get("/api/llamadas")
def listar() -> list[dict]:
    return _con_marca(db.listar())


@app.get("/api/llamadas/{llamada_id}")
def obtener(llamada_id: str) -> dict:
    fila = db.obtener(llamada_id)
    if not fila:
        raise HTTPException(404, "No existe")
    return _con_marca([fila])[0]


class Correccion(BaseModel):
    etiqueta: str | None


@app.post("/api/llamadas/{llamada_id}/etiqueta")
def corregir(llamada_id: str, c: Correccion) -> dict:
    if c.etiqueta is not None and c.etiqueta not in CATEGORIAS:
        raise HTTPException(400, "Etiqueta desconocida")
    if not db.corregir(llamada_id, c.etiqueta):
        raise HTTPException(404, "No existe")
    return {"ok": True}


@app.delete("/api/llamadas/{llamada_id}")
def borrar(llamada_id: str) -> dict:
    if not db.borrar(llamada_id):
        raise HTTPException(404, "No existe")
    borrar_grabacion(llamada_id)
    return {"ok": True}


class Marca(BaseModel):
    numero: str
    marca: str | None  # «confiable», «bloqueado» o None para quitarla


@app.post("/api/numeros/marca")
def marcar(m: Marca) -> dict:
    if m.marca not in (None, "confiable", "bloqueado"):
        raise HTTPException(400, "Marca desconocida")
    d = digitos(m.numero)
    if not d:
        raise HTTPException(400, "Un número oculto no se puede marcar")
    db.marcar(d, m.numero, m.marca, datetime.now().astimezone().isoformat(timespec="seconds"))
    return {"ok": True}


def _numeros() -> list[dict]:
    por_numero: dict[str, list[dict]] = {}
    for f in db.listar():
        por_numero.setdefault(f["llamada"]["numero"], []).append(f)
    marcas = db.marcas()
    salida = []
    for numero, filas in por_numero.items():
        etiquetas = Counter(_etiqueta(f) for f in filas)
        riesgo = max(RIESGO[e] for e in etiquetas)
        salida.append({
            "numero": numero,
            "llamadas": len(filas),
            "etiquetas": dict(etiquetas),
            "etiqueta_frecuente": etiquetas.most_common(1)[0][0],
            "ultima": max(f["llamada"]["inicio"] for f in filas),
            "riesgo": ["bajo", "bajo", "medio", "alto"][riesgo],
            "orden": riesgo,
            **{k: v for k, v in (marcas.get(digitos(numero)) or {}).items()
               if k in ("marca", "colgadas")},
        })
    return sorted(salida, key=lambda n: (-n["orden"], -n["llamadas"]))


@app.get("/api/numeros")
def numeros() -> list[dict]:
    return _numeros()


@app.get("/api/numeros.csv")
def exportar() -> StreamingResponse:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["numero", "llamadas", "etiqueta_frecuente", "riesgo", "ultima_llamada", "marca"])
    for n in _numeros():
        w.writerow([n["numero"], n["llamadas"], n["etiqueta_frecuente"], n["riesgo"],
                    n["ultima"], n.get("marca") or ""])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition":
                                      "attachment; filename=numeros-rita.csv"})


@app.get("/api/modelo")
def modelo() -> dict:
    return {
        "modelo": clasificador.nombre_modelo,
        "metricas": clasificador.metricas,
        "categorias": NOMBRES_CATEGORIA,
        "por_revisar": {"revisar": "Por revisar", "revisar_estafa": "Posible estafa"},
        "pistas": NOMBRES_PISTA,
        "usuario": USUARIO,
    }


class TextoLibre(BaseModel):
    texto: str


@app.post("/api/clasificar")
def clasificar(t: TextoLibre) -> dict:
    return clasificador.clasificar(t.texto)


# ---------- Páginas ----------

def _pagina(ruta: Path, **kw) -> FileResponse:
    # Sin esto el navegador puede mezclar una página vieja con una API nueva.
    return FileResponse(ruta, headers={"Cache-Control": "no-cache"}, **kw)


@app.get("/")
def pagina_llamada() -> FileResponse:
    return _pagina(ESTATICO / "llamada.html")


@app.get("/panel")
def pagina_panel() -> FileResponse:
    return _pagina(ESTATICO / "panel.html")


@app.get("/estilos.css")
def estilos() -> FileResponse:
    return _pagina(ESTATICO / "estilos.css")


@app.get("/fuentes/{archivo}")
def fuente(archivo: str) -> FileResponse:
    ruta = ESTATICO / "fuentes" / archivo
    # Solo los .woff2 de la carpeta, sin rutas relativas.
    if "/" in archivo or not archivo.endswith(".woff2") or not ruta.is_file():
        raise HTTPException(404)
    return FileResponse(ruta, media_type="font/woff2", headers={"Cache-Control": "max-age=86400"})


@app.get("/veredicto.js")
def veredicto_js() -> FileResponse:
    return _pagina(ESTATICO / "veredicto.js", media_type="text/javascript")
