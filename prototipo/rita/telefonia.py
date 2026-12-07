"""Rita contesta las llamadas del celular, por Bluetooth.

El celular se empareja con el PC como si el PC fuera el manos libres de un carro. PipeWire
(1.4 o superior) publica sus llamadas en D-Bus como `org.pipewire.Telephony`: aquí se
vigila si entra una, se contesta si el número es desconocido, se conversa y se cuelga.

Solo contesta llamadas que el usuario no haya atendido, y nunca cuando ya hay otra en
curso. No contesta los números en los que el usuario confía (contactos.txt o el panel); a
los que bloqueó les dice una frase y cuelga. Se activa con RITA_TELEFONIA=1.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import db
from .avisos import avisar, texto_llamada
from .sesion import Sesion, hablar
from .telefono_audio import SILENCIO_S, AudioTelefono

SERVICIO = os.environ.get("RITA_DBUS", "org.pipewire.Telephony")
RAIZ_DBUS = "/org/pipewire/Telephony"
IFAZ_LLAMADA = "org.pipewire.Telephony.Call1"
IFAZ_CELULAR = "org.pipewire.Telephony.AudioGateway1"

CONTACTOS = Path(os.environ.get("RITA_CONTACTOS",
                                Path(__file__).resolve().parent.parent / "contactos.txt"))
ESPERA_S = float(os.environ.get("RITA_ESPERA", "4"))  # para que el usuario alcance a contestar
MAX_LLAMADA_S = 180
ESPERA_VOZ_S = 8
MAX_SILENCIOS = 2
BLOQUEADO = ("Hola, soy Rita, la asistente automática de {usuario}. Este número está bloqueado, "
             "así que no puedo pasar su mensaje. Hasta luego.")


@dataclass(frozen=True)
class Llamada:
    ruta: str
    numero: str
    nombre: str
    estado: str


class Celular:
    """Las llamadas del celular, por D-Bus. Usa busctl para no agregar una biblioteca."""

    def _busctl(self, *args: str) -> str:
        r = subprocess.run(["busctl", "--user", "--json=short", "--timeout=3", *args],
                           capture_output=True, text=True, timeout=5, check=False)
        if r.returncode:
            raise OSError(r.stderr.strip() or "falló busctl")
        return r.stdout

    def _hijos(self, ruta: str) -> dict:
        salida = self._busctl("call", SERVICIO, ruta, "org.freedesktop.DBus.ObjectManager",
                              "GetManagedObjects")
        return json.loads(salida)["data"][0]

    def estado(self) -> tuple[bool, list[Llamada]]:
        """(¿hay un celular conectado?, sus llamadas). Lanza OSError si no hay servicio."""
        llamadas, conectado = [], False
        for ruta, ifaces in self._hijos(RAIZ_DBUS).items():
            if IFAZ_CELULAR not in ifaces:
                continue
            conectado = True
            for r, i in self._hijos(ruta).items():
                if IFAZ_LLAMADA in i:
                    p = {k: v["data"] for k, v in i[IFAZ_LLAMADA].items()}
                    llamadas.append(Llamada(r, p.get("LineIdentification", ""), p.get("Name", ""),
                                            p.get("State", "")))
        return conectado, llamadas

    def contestar(self, ll: Llamada) -> None:
        self._busctl("call", SERVICIO, ll.ruta, IFAZ_LLAMADA, "Answer")

    def colgar(self, ll: Llamada) -> None:
        self._busctl("call", SERVICIO, ll.ruta, IFAZ_LLAMADA, "Hangup")


def digitos(numero: str) -> str:
    """Los últimos 10 dígitos: así +57 310…, 57310… y 310… son el mismo número."""
    return re.sub(r"\D", "", numero)[-10:]


def leer_contactos(ruta: Path = CONTACTOS) -> set[str]:
    if not ruta.exists():
        return set()
    lineas = (li.split("#")[0] for li in ruta.read_text(encoding="utf-8").splitlines())
    return {d for d in map(digitos, lineas) if d}


def marca(numero: str) -> str | None:
    """«confiable», «bloqueado» o None, según lo que el usuario marcó en el panel."""
    d = digitos(numero)
    return (db.marcas().get(d) or {}).get("marca") if d else None


def es_conocido(ll: Llamada, contactos: set[str]) -> bool:
    d = digitos(ll.numero)
    if d and d in contactos:
        return True
    # El celular manda el nombre cuando el número está en sus contactos; algunos repiten el número.
    return bool(ll.nombre.strip()) and bool(d) and digitos(ll.nombre) != d


class Telefonia:
    """Hilo que vigila el celular y atiende las llamadas desconocidas, de a una."""

    def __init__(self, clasificador, usuario: str, celular: Celular | None = None,
                 crear_audio: Callable[[], AudioTelefono] = AudioTelefono, revisor=None) -> None:
        self.clasificador = clasificador
        self.revisor = revisor
        self.usuario = usuario
        self.celular = celular or Celular()
        self._crear_audio = crear_audio
        self._vivas: set[str] = set()
        self._colgar = threading.Event()
        self._parar = threading.Event()
        self._hilo: threading.Thread | None = None
        self._timbres: dict[str, float] = {}
        self._vistas: set[str] = set()
        self.situacion = "iniciando"
        self.detalle = ""
        self.conectado = False
        self.sesion: Sesion | None = None
        self.ultima: str | None = None

    # ---------- para el servidor ----------

    def iniciar(self) -> None:
        self._hilo = threading.Thread(target=self._vigilar, name="telefonia", daemon=True)
        self._hilo.start()

    def detener(self) -> None:
        self._parar.set()
        self._colgar.set()
        if self._hilo:
            self._hilo.join(timeout=10)

    def colgar(self) -> bool:
        if not self._hilo or self.sesion is None:
            return False
        self._colgar.set()
        return True

    def resumen(self) -> dict:
        s = self.sesion
        return {
            "activa": True,
            "situacion": self.situacion,
            "detalle": self.detalle,
            "conectado": self.conectado,
            "ultima": self.ultima,
            "llamada": s and {k: s.llamada[k] for k in ("id", "numero", "turnos", "datos", "latencias_ms")},
        }

    # ---------- vigilancia ----------

    def _poner(self, situacion: str, detalle: str = "") -> None:
        self.situacion, self.detalle = situacion, detalle

    def _consultar(self) -> list[Llamada]:
        try:
            self.conectado, llamadas = self.celular.estado()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
            self.conectado, llamadas = False, []
            self._poner("sin_servicio", str(e)[:200])
        else:
            if self.sesion is None and self.situacion != "bloqueando":
                self._poner("esperando" if self.conectado else "sin_celular",
                            self.detalle if self.situacion == "esperando" else "")
        self._vivas = {x.ruta for x in llamadas if x.estado != "disconnected"}
        return [x for x in llamadas if x.estado != "disconnected"]

    def _vigilar(self) -> None:
        while not self._parar.is_set():
            llamadas = self._consultar()
            self._vistas &= self._vivas
            self._timbres = {r: t for r, t in self._timbres.items() if r in self._vivas}
            elegida = self.elegir(llamadas)
            if elegida:
                self._vistas.add(elegida.ruta)
                try:
                    if marca(elegida.numero) == "bloqueado":
                        self._despedir(elegida)
                    else:
                        self._atender(elegida)
                except Exception as e:  # noqa: BLE001 - una llamada mala no debe apagar la telefonía
                    print(f"[telefonia] {e}")
                    self._poner("esperando", f"La última llamada falló: {e}")
            self._parar.wait(0.5)

    def elegir(self, llamadas: list[Llamada]) -> Llamada | None:
        """La llamada que Rita debe contestar ya, si hay alguna."""
        if len(llamadas) != 1:
            return None  # nada, o el usuario ya está en otra llamada
        ll = llamadas[0]
        if ll.estado != "incoming" or ll.ruta in self._vistas:
            return None
        if es_conocido(ll, leer_contactos()) or marca(ll.numero) == "confiable":
            self._vistas.add(ll.ruta)
            return None
        timbra_desde = self._timbres.setdefault(ll.ruta, time.monotonic())
        if time.monotonic() - timbra_desde < ESPERA_S:
            extra = " (bloqueado)" if marca(ll.numero) == "bloqueado" else ""
            self._poner("timbrando", f"Entra {ll.numero or 'un número oculto'}{extra}")
            return None
        return ll

    # ---------- conversación ----------

    def _atender(self, ll: Llamada) -> None:
        self._colgar.clear()
        sesion = None
        fin = time.monotonic() + MAX_LLAMADA_S
        latido = threading.Event()

        def seguir_llamada() -> None:
            while not latido.wait(0.5):
                self._consultar()

        def sigue() -> bool:
            return (ll.ruta in self._vivas and not self._colgar.is_set()
                    and time.monotonic() < fin)

        contestada = False
        try:
            with self._crear_audio() as audio:
                # Si el usuario contestó o colgó mientras se preparaba el audio, no se toca.
                actual = next((x for x in self._consultar() if x.ruta == ll.ruta), None)
                if actual is None or actual.estado != "incoming":
                    return
                audio.dirigir()
                sesion = Sesion(ll.numero or "oculto", self.usuario, canal="telefono")
                saludo, _ = hablar(sesion.saludo)
                self.celular.contestar(ll)
                contestada = True
                self.sesion = sesion
                self._poner("en_llamada")
                threading.Thread(target=seguir_llamada, daemon=True).start()
                try:
                    audio.esperar_conexion(sigue)
                    self._conversar(sesion, audio, saludo, sigue)
                    time.sleep(0.4)  # que alcance a salir el final de la despedida
                finally:
                    self._colgar_si_vive(ll)
        finally:
            latido.set()
            if contestada and sesion:
                self._poner("clasificando")
                r = sesion.cerrar(self.clasificador, self.revisor)
                self.ultima = sesion.id
                avisar(*texto_llamada(r["llamada"], r["clasificacion"]))
            self.sesion = None
            self._poner("esperando")

    def _despedir(self, ll: Llamada) -> None:
        """Número bloqueado: contesta, dice una frase y cuelga. No se clasifica ni se guarda."""
        latido = threading.Event()

        def seguir_llamada() -> None:
            while not latido.wait(0.5):
                self._consultar()

        def sigue() -> bool:
            return ll.ruta in self._vivas and not self._colgar.is_set()

        self._colgar.clear()
        contestada = False
        try:
            with self._crear_audio() as audio:
                actual = next((x for x in self._consultar() if x.ruta == ll.ruta), None)
                if actual is None or actual.estado != "incoming":
                    return
                audio.dirigir()
                wav, _ = hablar(BLOQUEADO.format(usuario=self.usuario))
                self.celular.contestar(ll)
                contestada = True
                self._poner("bloqueando", ll.numero)
                threading.Thread(target=seguir_llamada, daemon=True).start()
                try:
                    audio.esperar_conexion(sigue)
                    audio.decir(wav, sigue)
                    time.sleep(0.4)
                finally:
                    self._colgar_si_vive(ll)
        finally:
            latido.set()
            if contestada:
                db.contar_colgada(digitos(ll.numero))
                avisar("Rita: colgó a un número bloqueado", "No se guardó la llamada.")
            self._poner("esperando", "Colgó a un número bloqueado" if contestada else "")

    def _conversar(self, sesion: Sesion, audio: AudioTelefono, saludo: bytes,
                   sigue: Callable[[], bool]) -> None:
        self._poner("hablando")
        audio.decir(saludo, sigue)
        silencios = 0
        while sigue() and not sesion.terminada:
            audio.vaciar()
            self._poner("escuchando")
            wav = audio.escuchar(sigue, ESPERA_VOZ_S)
            if not sigue() and wav is None:
                return
            silencios = silencios + 1 if wav is None else 0
            if silencios > MAX_SILENCIOS:
                return  # llamada silenciosa: nadie habla
            self._poner("pensando")
            t = time.monotonic()
            r = sesion.turno(audio=wav) if wav else sesion.turno(texto="")
            if wav:
                # Desde que quien llama se calló, con la pausa que confirma el silencio.
                total = SILENCIO_S + time.monotonic() - t
                sesion.llamada.setdefault("latencias_totales_ms", []).append(int(total * 1000))
            self._poner("hablando")
            audio.decir(r["audio"], sigue)

    def _colgar_si_vive(self, ll: Llamada) -> None:
        try:
            if any(x.ruta == ll.ruta for x in self._consultar()):
                self.celular.colgar(ll)
        except (OSError, subprocess.SubprocessError) as e:
            print(f"[telefonia] no se pudo colgar: {e}")
