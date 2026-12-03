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
        textos: dict[int, str] = {}
        for f in frases:
            while self.ocupado():
                time.sleep(0.5)  # la llamada en curso necesita toda la CPU
            textos[f.turno], _ = voz.transcribir_con_confianza(
                f.audio, f.pregunta, modelo=modelo, ventana_s=VENTANA_S)
        cambios = 0
        for i, texto in textos.items():
            turno = llamada["turnos"][i]
            if texto and texto != turno["texto"]:  # vacío: se deja lo que se oyó en vivo
                turno["en_vivo"], turno["texto"] = turno["texto"], texto
                cambios += 1
        # Con el agente LLM los datos los saca el LLM; aquí solo se corrige el texto.
        if llamada["agente"] == "formulario":
            preguntas = {f.turno: (f.pregunta, f.pidio_repetir) for f in frases}
            revisados = datos_de(
                [(t["texto"], *preguntas.get(i, (None, False)))
                 for i, t in enumerate(llamada["turnos"]) if t["hablante"] == "llamante"])
            llamada["datos_en_vivo"] = dict(llamada["datos"])
            llamada["datos"] = {c: revisados[c] or v for c, v in llamada["datos"].items()}
        llamada["revision"] = {"estado": "lista", "modelo": "Whisper large-v3-turbo",
                               "cambios": cambios}
        self._guardar(llamada)
