"""Segunda transcripción, al colgar, con un modelo más grande.

En la llamada Rita usa un Whisper rápido, que con voz de teléfono se equivoca bastante. Al
terminar, en segundo plano, Whisper large-v3-turbo vuelve a transcribir cada frase (unos
4 s por frase en un portátil de 4 núcleos), y con eso se corrigen la transcripción, los
datos y la clasificación. El audio está solo en memoria y se suelta al terminar.

Si el modelo no está descargado (`descargar_modelos.py --revision`), no se hace nada.
"""

from __future__ import annotations

import ctypes
import os
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from . import db, voz
from .agente import datos_de

MODELO = os.environ.get("RITA_REVISION", str(voz.MODELOS / "whisper" / "large-v3-turbo-int8"))
VENTANA_S = 15


@dataclass
class Frase:
    turno: int             # posición en llamada["turnos"]
    pregunta: str | None   # lo que Rita acababa de preguntar
    audio: bytes
    pidio_repetir: bool = False


def disponible() -> bool:
    return MODELO not in ("", "0") and os.path.isfile(os.path.join(MODELO, "model.bin"))


def _devolver_memoria() -> None:
    """En Linux, la memoria del modelo no vuelve al sistema si no se pide."""
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


class Revisor:
    """Un hilo que revisa llamadas terminadas, de a una, cuando no hay otra en curso."""

    def __init__(self, clasificador, ocupado: Callable[[], bool] = lambda: False) -> None:
        self.clasificador = clasificador
        self.ocupado = ocupado
        self._cola: queue.Queue[tuple[dict, list[Frase]]] = queue.Queue()
        threading.Thread(target=self._trabajar, name="revision", daemon=True).start()

    def encolar(self, llamada: dict, frases: list[Frase]) -> None:
        self._cola.put((llamada, frases))

    def _trabajar(self) -> None:
        modelo = None
        while True:
            try:
                # Se suelta el modelo (~1,5 GB) cuando no hay nada más por revisar.
                llamada, frases = self._cola.get(timeout=1 if modelo else None)
            except queue.Empty:
                modelo = None
                _devolver_memoria()
                continue
            try:
                modelo = modelo or voz.cargar_whisper(MODELO)
                self._revisar(modelo, llamada, frases)
            except Exception as e:  # noqa: BLE001 - sin revisión queda lo que se entendió en vivo
                print(f"[revision] {llamada['id']}: {e}")
                llamada["revision"] = {"estado": "fallo"}
                self._guardar(llamada)
            llamada = frases = None  # que el audio no se quede en memoria

    def _guardar(self, llamada: dict) -> None:
        texto = " ".join(t["texto"] for t in llamada["turnos"] if t["hablante"] == "llamante")
        db.actualizar(llamada, self.clasificador.clasificar(texto, llamada["id"]))

    def _revisar(self, modelo, llamada: dict, frases: list[Frase]) -> None:
        oidos: dict[int, voz.Transcripcion] = {}
        for f in frases:
            while self.ocupado():
                time.sleep(0.5)  # la llamada en curso necesita toda la CPU
            oidos[f.turno] = voz.transcribir_con_confianza(
                f.audio, f.pregunta, modelo=modelo, ventana_s=VENTANA_S, mirar_copia=True)
        cambios = 0
        for i, oido in oidos.items():
            turno = llamada["turnos"][i]
            if not oido.texto:  # vacío: se deja lo que se oyó en vivo
                continue
            if oido.texto != turno["texto"]:
                turno["en_vivo"], turno["texto"] = turno["texto"], oido.texto
                cambios += 1
            turno["confianza"], turno["dudosa"] = round(oido.confianza, 2), oido.dudosa
            if oido.copiado:
                turno["copiado"] = oido.copiado
        # Con el agente LLM los datos los saca el LLM; aquí solo se corrige el texto.
        if llamada["agente"] == "formulario":
            preguntas = {f.turno: (f.pregunta, f.pidio_repetir) for f in frases}
            dichos = [(i, t) for i, t in enumerate(llamada["turnos"]) if t["hablante"] == "llamante"]
            revisados, origen = datos_de(
                [(t["texto"], *preguntas.get(i, (None, False))) for i, t in dichos])
            en_vivo = llamada.get("dudosos", [])
            llamada["datos_en_vivo"], llamada["dudosos_en_vivo"] = dict(llamada["datos"]), en_vivo
            llamada["datos"] = {c: revisados[c] or v for c, v in llamada["datos"].items()}
            # Un dato es dudoso si salió de una frase dudosa; si la revisión no lo encontró y
            # quedó el de la llamada, sigue como estaba.
            llamada["dudosos"] = [
                c for c in llamada["datos"]
                if (dichos[origen[c]][1].get("dudosa") if revisados[c] and c in origen
                    else c in en_vivo)]
        llamada["revision"] = {"estado": "lista", "modelo": "Whisper large-v3-turbo",
                               "cambios": cambios}
        self._guardar(llamada)
