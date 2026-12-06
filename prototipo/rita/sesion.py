"""Una llamada en curso. La usan igual el navegador y el teléfono."""

from __future__ import annotations

import copy
import os
import shutil
import time
import uuid
from datetime import datetime
from pathlib import Path

from . import db, revision, voz
from .agente import NO_LO_DIJO, nuevo_agente
from .telefono_audio import quitar_cortes


# Con RITA_GRABAR=1 se guarda el audio de cada frase, para medir y mejorar la transcripción
# con llamadas reales. Rita lo avisa en el saludo. La carpeta queda fuera de git.
GRABAR = os.environ.get("RITA_GRABAR") == "1"
GRABACIONES = Path(os.environ.get("RITA_GRABACIONES",
                                  Path(__file__).resolve().parent.parent / "grabaciones"))

# Con frases claras por teléfono la confianza queda sobre -0,5; adivinando, cerca de -0,9.
CONFIANZA_MIN = -0.6
REPETIR = "Perdón, se cortó y no le entendí bien. ¿Me repite el motivo, por favor?"


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Sesion:
    def __init__(self, numero: str, usuario: str, canal: str = "navegador") -> None:
        self.agente = nuevo_agente(usuario)
        self.id = uuid.uuid4().hex[:12]
        self.saludo = self.agente.saludo()
        if GRABAR:
            self.saludo = self.saludo.replace("se transcribe", "se graba y se transcribe")
        self._t0 = self.ultimo_turno = time.time()
        self._repitio = False
        self._frases: list[revision.Frase] = []  # para la revisión al colgar; solo en memoria
        self.llamada = {
            "id": self.id,
            "numero": numero.strip() or "desconocido",
            "canal": canal,
            "inicio": _ahora(),
            "fin": None,
            "turnos": [{"hablante": "rita", "texto": self.saludo, "t": 0.0}],
            "datos": self.agente.datos,
            "dudosos": [],  # datos sacados de frases que Whisper no entendió con seguridad
            "latencias_ms": [],
            "cortes_audio": 0,  # silencios que el Bluetooth metió en mitad de la voz
            "agente": self.agente.tipo,
        }

    @property
    def terminada(self) -> bool:
        return self.agente.terminada

    def turno(self, *, audio: bytes | None = None, texto: str | None = None) -> dict:
        """Procesa lo que dijo quien llama y devuelve la respuesta de Rita con su audio."""
        t = time.perf_counter()
        self.ultimo_turno = time.time()
        oido = None
        if audio is not None:
            limpio = audio
            if self.llamada["canal"] == "telefono":
                limpio, cortes = quitar_cortes(audio)
                self.llamada["cortes_audio"] += cortes
            oido = voz.transcribir_con_confianza(limpio, self.agente.preguntado)
            texto = oido.texto
        texto = (texto or "").strip()
        asr_ms = int((time.perf_counter() - t) * 1000)

        if audio is not None and GRABAR:
            self._grabar(audio, texto)

        if audio is not None and revision.disponible():
            self._frases.append(revision.Frase(len(self.llamada["turnos"]), self.agente.preguntado, limpio))

        t = time.perf_counter()
        antes = dict(self.agente.datos)
        # Si el motivo se entendió mal, se pide repetir una vez antes de darlo por dicho.
        if (oido and texto and oido.confianza < CONFIANZA_MIN and not self._repitio
                and self.agente.preguntado == "motivo"):
            self._repitio = True
            respuesta = REPETIR
            if self._frases:
                self._frases[-1].pidio_repetir = True
        else:
            respuesta = self.agente.responder(texto)
        agente_ms = int((time.perf_counter() - t) * 1000)

        wav, tts_ms = hablar(respuesta)
        total = asr_ms + agente_ms + tts_ms

        momento = round(time.time() - self._t0, 1)
        dicho = {"hablante": "llamante", "texto": texto, "t": momento}
        if oido:
            dicho["confianza"] = round(oido.confianza, 2)
            dicho["dudosa"] = oido.dudosa
            if oido.dudosa:
                self.llamada["dudosos"] += [c for c, v in self.agente.datos.items()
                                            if v != antes[c] and v != NO_LO_DIJO]
        self.llamada["turnos"].append(dicho)
        self.llamada["turnos"].append({"hablante": "rita", "texto": respuesta, "t": momento})
        self.llamada["latencias_ms"].append(total)
        self.llamada["datos"] = self.agente.datos
        return {
            "transcripcion": texto,
            "respuesta": respuesta,
            "audio": wav,
            "datos": self.agente.datos,
            "dudosos": self.llamada["dudosos"],
            "terminar": self.agente.terminada,
            "tiempos_ms": {"voz_a_texto": asr_ms, "agente": agente_ms, "texto_a_voz": tts_ms,
                           "total": total},
        }

    def _grabar(self, audio: bytes, texto: str) -> None:
        carpeta = GRABACIONES / self.id
        carpeta.mkdir(parents=True, exist_ok=True)
        n = len(self.llamada["turnos"]) // 2 + 1
        (carpeta / f"{n:02d}.wav").write_bytes(audio)
        # Columnas: archivo, lo que Rita preguntó, lo que entendió y, a mano, lo que se dijo.
        with (carpeta / "frases.tsv").open("a", encoding="utf-8") as f:
            f.write(f"{n:02d}.wav\t{self.agente.preguntado or ''}\t{texto}\t\n")

    def cerrar(self, clasificador, revisor: revision.Revisor | None = None) -> dict:
        """Clasifica lo que dijo quien llama, guarda la llamada y la manda a revisar."""
        self.llamada["fin"] = _ahora()
        frases, self._frases = self._frases, []
        if revisor and frases:
            self.llamada["revision"] = {"estado": "pendiente"}
        texto = " ".join(t["texto"] for t in self.llamada["turnos"] if t["hablante"] == "llamante")
        clasif = clasificador.clasificar(texto, self.id)
        db.guardar(self.llamada, clasif)
        if revisor and frases:
            # Copia: la revisión cambia la llamada mientras el servidor responde con esta.
            revisor.encolar(copy.deepcopy(self.llamada), frases)
        return {"llamada": self.llamada, "clasificacion": clasif}


def borrar_grabacion(llamada_id: str) -> None:
    carpeta = GRABACIONES / llamada_id
    if llamada_id.isalnum() and carpeta.is_dir():
        shutil.rmtree(carpeta)


def hablar(texto: str) -> tuple[bytes, int]:
    t = time.perf_counter()
    wav = voz.sintetizar(texto)
    return wav, int((time.perf_counter() - t) * 1000)
