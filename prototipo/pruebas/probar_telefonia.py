"""Prueba la telefonía completa sin celular: D-Bus y audio de PipeWire simulados.

Uso:  .venv/bin/python pruebas/probar_telefonia.py
No toca rita.db: las llamadas de prueba van a un directorio temporal.
"""

import io
import os
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
os.environ["RITA_DBUS"] = "org.rita.CelularDePrueba"
os.environ.setdefault("RITA_ESPERA", "1.5")
os.environ.setdefault("RITA_AVISOS", "0")  # sin avisos de escritorio en la prueba

import numpy as np  # noqa: E402
from faster_whisper.audio import decode_audio  # noqa: E402

from rita import db, revision, telefonia, telefono_audio, voz  # noqa: E402
from rita.clasificador import Clasificador  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="rita-prueba-"))
db.RUTA = TMP / "prueba.db"
telefonia.CONTACTOS = TMP / "contactos.txt"
telefonia.CONTACTOS.write_text("+57 310 000 0001  # mamá\n", encoding="utf-8")
_leer = telefonia.leer_contactos
telefonia.leer_contactos = lambda: _leer(TMP / "contactos.txt")
fallas = []


def revisar(que: str, ok: bool, detalle="") -> None:
    print(("  ok    " if ok else "  FALLA ") + que, detalle)
    if not ok:
        fallas.append(que)


def frase(texto: str, i: int) -> str:
    """La frase a 8 kHz y con un poco de ruido, como en una línea telefónica."""
    x = decode_audio(io.BytesIO(voz.sintetizar(texto)), sampling_rate=8000)
    x = x + np.random.default_rng(i).normal(0, 0.004, len(x))
    ruta = TMP / f"frase{i}.raw"
    (np.clip(x, -1, 1) * 32767).astype("<i2").tofile(ruta)
    return str(ruta)


def caso(titulo: str, numero: str, nombre: str = "", frases=(), limite=70, **entorno):
    print(f"\n{titulo}")
    tel = telefonia.Telefonia(CLASIFICADOR, "Ángel", revisor=REVISOR)
    rutas = [frase(t, i) for i, t in enumerate(frases)]
    sim = subprocess.Popen(
        ["/usr/bin/python3", str(AQUI / "celular_simulado.py"), os.environ["RITA_DBUS"], numero, nombre,
         str(TMP / "oyo.raw"), *rutas],
        stdout=subprocess.PIPE, text=True, env={**os.environ, **entorno})
    eventos = []
    hilo = threading.Thread(target=lambda: eventos.extend(x.strip() for x in sim.stdout), daemon=True)
    hilo.start()
    time.sleep(1)
    aislada = []
    tel.iniciar()
    fin = time.monotonic() + limite
    while sim.poll() is None and time.monotonic() < fin:
        if tel.situacion in ("hablando", "escuchando", "pensando"):
            o = telefono_audio._objetos()
            f = telefono_audio.flujos_del_celular(o)
            if len(f) == 2:
                aislada.append(telefono_audio._enlazado_solo_a(o, f["habla"], "entra", "rita_mic"))
        if entorno.get("SIM_SIN_CONTESTAR") and time.monotonic() > fin - limite + 6:
            break
        time.sleep(0.5)
    sim.terminate()
    sim.wait()
    hilo.join(2)
    tel.detener()
    fin = time.monotonic() + 60
    while time.monotonic() < fin and any(
            (f["llamada"].get("revision") or {}).get("estado") == "pendiente" for f in db.listar()):
        time.sleep(0.5)
    filas = db.listar()
    for f in filas:
        db.borrar(f["llamada"]["id"])
    restos = [n for n in map(lambda o: telefono_audio._props(o).get("node.name"), telefono_audio._objetos())
              if n and n.startswith("rita_")]
    revisar("no quedan dispositivos virtuales", not restos, restos or "")
    return tel, eventos, filas, aislada


print("Preparando modelos…")
voz.precargar()
CLASIFICADOR = Clasificador()
REVISOR = revision.Revisor(CLASIFICADOR) if revision.disponible() else None

tel, ev, filas, aislada = caso(
    "1. Estafa de un número desconocido", "+573205550101", frases=[
        "Buenas tardes, le habla Carlos Ruiz, del área de seguridad del Banco Andino.",
        "Detectamos una compra sospechosa en su tarjeta, necesito que me diga el código que le llegó por mensaje."])
for e in ev:
    print("      ", e)
revisar("Rita contestó y colgó", "contestada" in ev and "colgada" in ev)
revisar("quedó guardada una llamada", len(filas) == 1)
if filas:
    ll, c = filas[0]["llamada"], filas[0]["clasificacion"]
    for t in ll["turnos"]:
        print("      ", t["hablante"][:8].ljust(9), t["texto"])
    if REVISOR:
        revisar("se revisó al colgar", (ll.get("revision") or {}).get("estado") == "lista", ll.get("revision"))
    revisar("con el número y el canal", ll["numero"] == "+573205550101" and ll["canal"] == "telefono")
    revisar("entendió el nombre", (ll["datos"]["nombre"] or "").startswith("Carlos"), ll["datos"])
    revisar("la marcó como estafa", c["etiqueta"] == "estafa", (c["etiqueta"], c["confianza"], c["revisar"]))
revisar("el micrófono de la sala no entra mientras conversan", bool(aislada) and all(aislada), f"{sum(aislada)}/{len(aislada)}")
oido = np.fromfile(TMP / "oyo.raw", dtype="<i2") if (TMP / "oyo.raw").exists() else np.zeros(1)
with wave.open(str(TMP / "oyo.wav"), "wb") as w:
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
    w.writeframes(oido.astype("<i2").tobytes())
texto = voz.transcribir((TMP / "oyo.wav").read_bytes())
revisar("quien llama oyó a Rita", "rita" in texto.lower() or "asistente" in texto.lower(), texto[:160])

tel, ev, filas, _ = caso("2. Un contacto del archivo", "3100000001", SIM_SIN_CONTESTAR="1", limite=12)
revisar("Rita no contestó", "contestada" not in ev and not filas)

tel, ev, filas, _ = caso("3. El celular manda el nombre del contacto", "+573205550102", "Tía Marta",
                         SIM_SIN_CONTESTAR="1", limite=12)
revisar("Rita no contestó", "contestada" not in ev and not filas)

tel, ev, filas, _ = caso("4. El usuario contesta primero", "+573205550103", SIM_CONTESTA_USUARIO="1", limite=14)
revisar("Rita no se metió ni colgó", "contestada" not in ev and "colgada" not in ev and not filas)

tel, ev, filas, _ = caso("5. Quien llama cuelga a la mitad, número oculto", "", frases=["Buenas, ¿con quién hablo?"],
                         SIM_CUELGA_TRAS="1")
revisar("la llamada queda guardada", len(filas) == 1 and filas[0]["llamada"]["numero"] == "oculto", ev)

tel, ev, filas, _ = caso("6. Llamada silenciosa", "+573205550104", limite=80)
revisar("Rita colgó sola", "colgada" in ev)
revisar("quedó como no identificable", len(filas) == 1 and filas[0]["clasificacion"]["etiqueta"] == "no_identificable")

db.marcar(telefonia.digitos("+573205550105"), "+573205550105", "confiable", "2026-12-07T00:00:00-05:00")
tel, ev, filas, _ = caso("7. Un número de confianza marcado en el panel", "+573205550105",
                         SIM_SIN_CONTESTAR="1", limite=12)
revisar("Rita no contestó", "contestada" not in ev and not filas)

db.marcar(telefonia.digitos("+573205550106"), "+573205550106", "bloqueado", "2026-12-07T00:00:00-05:00")
tel, ev, filas, _ = caso("8. Un número bloqueado en el panel", "+573205550106", limite=40)
revisar("Rita contestó y colgó", "contestada" in ev and "colgada" in ev, ev)
revisar("no guardó la llamada", not filas)
revisar("contó la colgada", db.marcas()[telefonia.digitos("+573205550106")]["colgadas"] == 1)

print(f"\n{'Todo bien.' if not fallas else 'Fallaron: ' + '; '.join(fallas)}")
sys.exit(bool(fallas))
