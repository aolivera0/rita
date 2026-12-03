"""Audio de una llamada del celular, por Bluetooth (PipeWire 1.4 o superior).

Cuando el PC hace de manos libres, PipeWire muestra la llamada como dos flujos:

- uno de salida, con lo que dice quien llama, que por defecto va a los parlantes;
- uno de entrada, con lo que oirá quien llama, que por defecto viene del micrófono.

Aquí se crean un parlante y un micrófono virtuales y se conectan esos dos flujos a ellos,
así Rita oye y habla por la llamada sin que entre el micrófono de la sala:

    quien llama ─► rita_oido (parlante virtual) ─► grabación ─► detector de voz
    Piper ─► rita_voz (parlante virtual) ─► rita_mic (micrófono virtual) ─► quien llama

Se usan las herramientas de PipeWire (pw-loopback, pw-cat, pw-dump, pw-metadata), que ya
vienen con el sistema, en vez de agregar una biblioteca de audio.
"""

from __future__ import annotations

import io
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import wave
from collections import deque
from collections.abc import Callable

import numpy as np

TASA = 16000
VENTANA = 512                     # muestras que espera Silero (32 ms)
CONTEXTO_VAD = 31                 # ventanas previas que se le dan (≈ 1 s)
UMBRAL_VOZ = 0.5
MIN_VOZ_S = 0.25
SILENCIO_S = float(os.environ.get("RITA_SILENCIO", "0.8"))
MAX_VOZ_S = 15.0
PREVIO_S = 0.4
# Cortes del Bluetooth, en muestras (ver quitar_cortes).
CORTE_MIN, CORTE_MAX = int(0.01 * TASA), int(0.2 * TASA)
BORDE, TEMBLOR = 40, 50           # 2,5 ms a cada lado; por debajo de eso no es voz
# Con RITA_ESCUCHAR=1 la llamada también suena en los parlantes (para la demostración).
ESCUCHAR = os.environ.get("RITA_ESCUCHAR", "0") == "1"
PERFIL = "headset-audio-gateway"  # el celular es la puerta de audio; el PC, el manos libres


class ErrorAudio(RuntimeError):
    pass


def _correr(*args: str) -> str:
    return subprocess.run(args, capture_output=True, text=True, timeout=5, check=True).stdout


def _objetos() -> list[dict]:
    return json.loads(_correr("pw-dump"))


def _props(o: dict) -> dict:
    return (o.get("info") or {}).get("props") or {}


def flujos_del_celular(objetos: list[dict]) -> dict[str, int]:
    """Los nodos de la llamada: {'oye': id, 'habla': id}, los que existan."""
    flujos = {}
    for o in objetos:
        if o.get("type") != "PipeWire:Interface:Node":
            continue
        p = _props(o)
        if p.get("api.bluez5.profile") != PERFIL:
            continue
        if p.get("media.class") == "Stream/Output/Audio":
            flujos["oye"] = o["id"]
        elif p.get("media.class") == "Stream/Input/Audio":
            flujos["habla"] = o["id"]
    return flujos


def _enlazado_solo_a(objetos: list[dict], flujo: int, sentido: str, destino: str) -> bool:
    """¿El flujo tiene enlaces y todos van a `destino`? Así se sabe que el micrófono no entra."""
    nombres = {o["id"]: _props(o).get("node.name") for o in objetos
               if o.get("type") == "PipeWire:Interface:Node"}
    propio, otro = (("output-node-id", "input-node-id") if sentido == "sale"
                    else ("input-node-id", "output-node-id"))
    extremos = [nombres.get(o["info"][otro]) for o in objetos
                if o.get("type") == "PipeWire:Interface:Link" and o.get("info")
                and o["info"].get(propio) == flujo]
    return bool(extremos) and all(e == destino for e in extremos)


def quitar_cortes(wav: bytes) -> tuple[bytes, int]:
    """Quita los silencios que el Bluetooth mete en mitad de la voz; dice cuántos eran.

    Cuando un paquete se demora, PipeWire rellena con ceros y la voz sigue después donde
    iba: en las grabaciones la onda empalma a los dos lados del hueco. Por eso se quitan en
    vez de rellenarlos. Una pausa de verdad no es cero exacto, o empieza poco a poco.
    """
    with wave.open(io.BytesIO(wav)) as w:
        params, x = w.getparams(), np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    marcas = np.diff(np.concatenate([[0], (np.abs(x.astype("int32")) <= 1).astype("int8"), [0]]))
    tramos, desde, cortes = [], 0, 0
    for a, b in zip(np.flatnonzero(marcas == 1), np.flatnonzero(marcas == -1), strict=True):
        if not CORTE_MIN <= b - a <= CORTE_MAX or a < 2 * BORDE or b + 2 * BORDE > len(x):
            continue
        # El filtro que baja la tasa deja un temblor de ~1 ms en cada borde: también se quita.
        antes, despues = x[a - BORDE:a], x[b:b + BORDE]
        fuerte_a = np.flatnonzero(np.abs(antes.astype("int32")) > TEMBLOR)
        fuerte_b = np.flatnonzero(np.abs(despues.astype("int32")) > TEMBLOR)
        if not len(fuerte_a) or not len(fuerte_b):
            continue
        tramos.append(x[desde:a - BORDE + fuerte_a[-1] + 1])
        desde = b + fuerte_b[0]
        cortes += 1
    if not cortes:
        return wav, 0
    tramos.append(x[desde:])
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams(params)
        w.writeframes(np.concatenate(tramos).tobytes())
    return buf.getvalue(), cortes


class DetectorDeVoz:
    """Silero, ventana por ventana, con un segundo de contexto."""

    def __init__(self) -> None:
        from faster_whisper.vad import get_vad_model
        self._modelo = get_vad_model()
        self._ventanas: deque[np.ndarray] = deque(maxlen=CONTEXTO_VAD + 1)

    def reiniciar(self) -> None:
        self._ventanas.clear()

    def hay_voz(self, ventana: np.ndarray) -> bool:
        self._ventanas.append(ventana.astype("float32") / 32768)
        return float(self._modelo(np.concatenate(self._ventanas)).ravel()[-1]) >= UMBRAL_VOZ


class AudioTelefono:
    """Se usa con `with`: crea los dispositivos virtuales y los quita al salir."""

    def __init__(self) -> None:
        self._procesos: list[subprocess.Popen] = []
        self._cola: queue.Queue[np.ndarray] = queue.Queue()
        self._dirigidos: set[int] = set()
        self._vad = DetectorDeVoz()
        self._cerrado = False

    # ---------- dispositivos virtuales ----------

    def __enter__(self) -> AudioTelefono:
        try:
            # Prioridad baja: que nunca se vuelvan el parlante o el micrófono del PC.
            comun = "priority.session=1 audio.position=[MONO]"
            self._lanzar("pw-loopback", "-n", "rita-voz", "-c", "1", "-m", "[MONO]",
                         "--capture-props", f"{{ media.class=Audio/Sink node.name=rita_voz {comun} }}",
                         "--playback-props", f"{{ media.class=Audio/Source node.name=rita_mic {comun} }}")
            self._lanzar("pw-loopback", "-n", "rita-oido", "-c", "1", "-m", "[MONO]",
                         "--capture-props", f"{{ media.class=Audio/Sink node.name=rita_oido {comun} }}",
                         "--playback-props", "{ node.name=rita_parlante node.autoconnect=%s }"
                         % ("true" if ESCUCHAR else "false"))
            self._seriales = self._esperar_nodos({"rita_mic", "rita_oido"})
            self._grabadora = self._lanzar(
                "pw-record", "--raw", "--rate", str(TASA), "--channels", "1", "--format", "s16",
                "--latency", "100ms", "-P", "{ stream.capture.sink=true node.name=rita_grabadora }",
                "--target", "rita_oido", "-", stdout=subprocess.PIPE)
            threading.Thread(target=self._leer, daemon=True).start()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_) -> None:
        self._cerrado = True
        for flujo in self._dirigidos:
            subprocess.run(["pw-metadata", "-d", str(flujo), "target.object"],
                           capture_output=True, check=False, timeout=5)
        for p in reversed(self._procesos):
            p.terminate()
        for p in self._procesos:
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()

    def _lanzar(self, *args: str, stdout=subprocess.DEVNULL) -> subprocess.Popen:
        p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=stdout, stderr=subprocess.DEVNULL)
        self._procesos.append(p)
        return p

    def _esperar_nodos(self, nombres: set[str], limite: float = 3.0) -> dict[str, str]:
        fin = time.monotonic() + limite
        while time.monotonic() < fin:
            seriales = {_props(o).get("node.name"): str(_props(o).get("object.serial")) for o in _objetos()
                        if _props(o).get("node.name") in nombres}
            if set(seriales) == nombres:
                return seriales
            time.sleep(0.1)
        raise ErrorAudio("PipeWire no creó los dispositivos virtuales de Rita")

    # ---------- conexión con la llamada ----------

    def dirigir(self) -> bool:
        """Lleva los flujos de la llamada a los dispositivos de Rita. ¿Quedó aislada?"""
        objetos = _objetos()
        flujos = flujos_del_celular(objetos)
        for cual, destino in (("oye", "rita_oido"), ("habla", "rita_mic")):
            flujo = flujos.get(cual)
            if flujo is not None and flujo not in self._dirigidos:
                _correr("pw-metadata", str(flujo), "target.object", self._seriales[destino], "Spa:Id")
                self._dirigidos.add(flujo)
        return (len(flujos) == 2
                and _enlazado_solo_a(objetos, flujos["oye"], "sale", "rita_oido")
                and _enlazado_solo_a(objetos, flujos["habla"], "entra", "rita_mic"))

    def esperar_conexion(self, sigue: Callable[[], bool], limite: float = 6.0) -> None:
        fin = time.monotonic() + limite
        while time.monotonic() < fin and sigue():
            if self.dirigir():
                return
            time.sleep(0.15)
        if sigue():
            raise ErrorAudio("no se pudo conectar el audio de la llamada con Rita")

    # ---------- hablar y escuchar ----------

    def decir(self, wav: bytes, sigue: Callable[[], bool]) -> None:
        """Dice un WAV por la llamada; se corta si la llamada termina."""
        with tempfile.NamedTemporaryFile(suffix=".wav", prefix="rita-") as f:
            f.write(wav)
            f.flush()
            p = self._lanzar("pw-cat", "--playback", "--target", "rita_voz", f.name)
            eco = self._lanzar("pw-cat", "--playback", f.name) if ESCUCHAR else None
            with wave.open(io.BytesIO(wav)) as w:
                limite = time.monotonic() + w.getnframes() / w.getframerate() + 3
            while p.poll() is None and time.monotonic() < limite and sigue():
                time.sleep(0.05)
            for x in filter(None, (p, eco)):
                if x.poll() is None:
                    x.terminate()
                x.wait(timeout=2)
                self._procesos.remove(x)

    def vaciar(self) -> None:
        """Descarta lo que se oyó mientras Rita pensaba o hablaba."""
        while True:
            try:
                self._cola.get_nowait()
            except queue.Empty:
                return

    def escuchar(self, sigue: Callable[[], bool], espera: float) -> bytes | None:
        """El WAV de lo siguiente que diga quien llama; None si nadie habló en `espera` s."""
        self._vad.reiniciar()
        por_s = TASA / VENTANA
        previo: deque[np.ndarray] = deque(maxlen=int(PREVIO_S * por_s))
        frase: list[np.ndarray] = []
        con_voz = callado = 0
        fin = time.monotonic() + espera
        while sigue():
            try:
                ventana = self._cola.get(timeout=0.3)
            except queue.Empty:
                if self._grabadora.poll() is not None:
                    raise ErrorAudio("la grabación de la llamada se detuvo") from None
                ventana = None
            if ventana is None:
                # La llamada dejó de mandar audio: cuenta como silencio.
                if frase or time.monotonic() > fin:
                    break
                continue
            voz = self._vad.hay_voz(ventana)
            if not frase:
                previo.append(ventana)
                if voz:
                    frase, con_voz, callado = list(previo), 1, 0
                elif time.monotonic() > fin:
                    return None
                continue
            frase.append(ventana)
            con_voz, callado = con_voz + voz, 0 if voz else callado + 1
            if callado / por_s >= SILENCIO_S:
                if con_voz / por_s >= MIN_VOZ_S:
                    break
                frase, con_voz, callado = [], 0, 0  # un golpe o un clic, no una frase
            elif len(frase) / por_s >= MAX_VOZ_S:
                break
        if con_voz / por_s < MIN_VOZ_S:
            return None
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(TASA)
            w.writeframes(np.concatenate(frase).tobytes())
        return buf.getvalue()

    def _leer(self) -> None:
        salida = self._grabadora.stdout
        while not self._cerrado:
            datos = salida.read(VENTANA * 2)
            if len(datos) < VENTANA * 2:
                return
            self._cola.put(np.frombuffer(datos, dtype="<i2"))
