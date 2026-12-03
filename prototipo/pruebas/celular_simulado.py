"""Un celular de mentiras: imita en D-Bus y en PipeWire lo que aparece con uno real.

Lo lanza `probar_telefonia.py` con el Python del sistema (necesita python3-dbus y
python3-gi). Entra una llamada; si la contestan, dice cada WAV cuando Rita se calla.

Uso: celular_simulado.py SERVICIO NUMERO NOMBRE SALIDA.raw [frase.raw ...]   (8 kHz, s16, mono)
Opciones por variable de entorno: SIM_CUELGA_TRAS=n (cuelga tras decir n frases),
SIM_CONTESTA_USUARIO=1 (el usuario contesta en el celular a los 0,5 s).
"""

import array
import os
import subprocess
import sys
import threading
import time

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

TASA, BLOQUE = 8000, 160
PROPS = "{ api.bluez5.profile=headset-audio-gateway node.name=%s }"
OM = "org.freedesktop.DBus.ObjectManager"
LLAMADA = "org.pipewire.Telephony.Call1"
CELULAR = "org.pipewire.Telephony.AudioGateway1"

servicio, numero, nombre, salida, *frases = sys.argv[1:]
cuelga_tras = int(os.environ.get("SIM_CUELGA_TRAS", "0"))
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
nombre_bus = dbus.service.BusName(servicio, bus)
bucle = GLib.MainLoop()
estado = "incoming"


def registrar(*cosas):
    print(*cosas, flush=True)


class Llamada(dbus.service.Object):
    @dbus.service.method(LLAMADA)
    def Answer(self):
        global estado
        if estado != "incoming":
            raise dbus.DBusException("estado " + estado)
        registrar("contestada")
        estado = "active"
        threading.Thread(target=conversar, daemon=True).start()

    @dbus.service.method(LLAMADA)
    def Hangup(self):
        registrar("colgada")
        terminar()


class Celular(dbus.service.Object):
    @dbus.service.method(OM, out_signature="a{oa{sa{sv}}}")
    def GetManagedObjects(self):
        if estado == "disconnected":
            return dbus.Dictionary({}, signature="oa{sa{sv}}")
        p = {"LineIdentification": numero, "Name": nombre, "State": estado,
             "IncomingLine": "", "Multiparty": False}
        return {dbus.ObjectPath("/org/pipewire/Telephony/ag1/call1"):
                {LLAMADA: dbus.Dictionary(p, signature="sv")}}


class Raiz(dbus.service.Object):
    @dbus.service.method(OM, out_signature="a{oa{sa{sv}}}")
    def GetManagedObjects(self):
        p = dbus.Dictionary({"Address": "00:00:00:00:00:00"}, signature="sv")
        return {dbus.ObjectPath("/org/pipewire/Telephony/ag1"): {CELULAR: p}}


procesos = []


def terminar():
    global estado
    estado = "disconnected"
    for p in procesos:
        p.terminate()
    GLib.timeout_add(2500, bucle.quit)


def conversar():
    base = ["--raw", "--rate", str(TASA), "--channels", "1", "--format", "s16", "--latency", "20ms"]
    voz = subprocess.Popen(["pw-cat", "--playback", *base, "-P", PROPS % "bluez_input.prueba", "-"],
                           stdin=subprocess.PIPE)
    oido = subprocess.Popen(["pw-record", *base, "-P", PROPS % "bluez_output.prueba", "-"],
                            stdout=subprocess.PIPE)
    procesos.extend([voz, oido])
    ultima = [0.0]      # último momento en que se oyó a Rita
    hablo = [False]

    def oir():
        with open(salida, "wb") as f:
            while True:
                b = oido.stdout.read(BLOQUE * 2)
                if not b:
                    return
                f.write(b)
                a = array.array("h", b)
                if a and max(map(abs, a)) > 900:
                    ultima[0], hablo[0] = time.monotonic(), True

    threading.Thread(target=oir, daemon=True).start()
    pendientes, actual, dichas, fin_frase = list(frases), b"", 0, 0.0
    reloj = time.monotonic()
    try:
        while estado == "active":
            if not actual and pendientes and hablo[0] and time.monotonic() - ultima[0] > 1.0:
                with open(pendientes.pop(0), "rb") as f:
                    actual = f.read()
                dichas += 1
                hablo[0] = False
            bloque, actual = actual[:BLOQUE * 2], actual[BLOQUE * 2:]
            if bloque and not actual:
                fin_frase = time.monotonic()
                registrar("frase", dichas)
            if hablo[0] and fin_frase:
                registrar(f"respuesta {ultima[0] - fin_frase:.2f}")
                fin_frase = 0.0
            voz.stdin.write(bloque.ljust(BLOQUE * 2, b"\0"))
            voz.stdin.flush()
            if cuelga_tras and dichas >= cuelga_tras and not actual:
                registrar("cuelga quien llama")
                return terminar()
            reloj += BLOQUE / TASA
            time.sleep(max(0, reloj - time.monotonic()))
    except BrokenPipeError:
        pass


def contesta_usuario():
    global estado
    registrar("contesta el usuario")
    estado = "active"
    GLib.timeout_add(8000, terminar)


raiz = Raiz(nombre_bus, "/org/pipewire/Telephony")
celular = Celular(nombre_bus, "/org/pipewire/Telephony/ag1")
llamada = Llamada(nombre_bus, "/org/pipewire/Telephony/ag1/call1")
if os.environ.get("SIM_CONTESTA_USUARIO"):
    GLib.timeout_add(500, contesta_usuario)
GLib.timeout_add(100000, bucle.quit)
registrar("timbra")
bucle.run()
