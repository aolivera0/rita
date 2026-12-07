"""Avisos de escritorio cuando Rita termina una llamada, con notify-send.

No llevan el número: el aviso puede salir en una pantalla que ven otros. Se apagan con
RITA_AVISOS=0.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from .agente import NO_LO_DIJO

ACTIVOS = os.environ.get("RITA_AVISOS", "1") != "0"

TITULOS = {
    "estafa": "Probable estafa",
    "comercial": "Llamada comercial",
    "cobranza": "Cobranza",
    "encuesta": "Encuesta",
    "legitima": "Parece legítima",
    "equivocada": "Número equivocado",
    "no_identificable": "No se pudo identificar",
}


def avisar(titulo: str, cuerpo: str = "", urgente: bool = False) -> bool:
    """Muestra el aviso si hay escritorio. Nunca falla: un aviso perdido no importa."""
    if not ACTIVOS or not shutil.which("notify-send"):
        return False
    try:
        subprocess.Popen(
            ["notify-send", "--app-name=Rita", "--urgency", "critical" if urgente else "normal",
             "--icon", "call-start", titulo, cuerpo],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return True


def texto_llamada(llamada: dict, clasificacion: dict) -> tuple[str, str, bool]:
    """(título, cuerpo, urgente) del aviso de una llamada que terminó."""
    etiqueta = clasificacion["etiqueta"]
    titulo = TITULOS.get(etiqueta, etiqueta)
    if clasificacion.get("revisar"):
        titulo = "Posible estafa, por revisar" if etiqueta == "estafa" else "Llamada por revisar"
    datos = llamada.get("datos") or {}
    quien = " · ".join(v for k in ("nombre", "entidad")
                       if (v := (datos.get(k) or "").strip()) and v != NO_LO_DIJO)
    motivo = (datos.get("motivo") or "").strip()
    if motivo == NO_LO_DIJO:
        motivo = ""
    if len(motivo) > 90:
        motivo = motivo[:89].rstrip() + "…"
    cuerpo = "\n".join(x for x in (quien or "No dijo quién era", motivo and f"«{motivo}»") if x)
    return f"Rita: {titulo}", cuerpo, etiqueta == "estafa"
