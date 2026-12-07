"""Pasa el conjunto de prueba por voz sintética, calidad de teléfono y Whisper.

Sirve para medir el clasificador con lo que de verdad le llega en una llamada: el texto
que entendió Whisper, no el del guion. Cada turno de quien llama se dice con Piper
(alternando dos voces que no son la de Rita), se pasa a calidad de teléfono (300–3400 Hz,
8 kHz, ley μ, como el audio Bluetooth HFP) y se transcribe con el mismo código de la app.

Limitaciones: voces sintéticas y sin acento colombiano, sin ruido de fondo ni cortes.
Whisper recibe el contexto genérico, no el de la pregunta que hizo Rita.

Uso (desde prototipo/):
    PYTHONPATH=. .venv/bin/python pruebas/transcribir_prueba.py small large-v3-turbo-int8
Deja ../clasificador/datos/transcripciones/prueba_<modelo>.jsonl y el WER en pantalla.
"""

import hashlib
import io
import json
import re
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path

from piper import PiperVoice

from rita import voz

CLASIFICADOR = Path(__file__).resolve().parents[2] / "clasificador"
sys.path.insert(0, str(CLASIFICADOR))
from rita_clasificador.datos import DATOS, cargar_dataset, leer_jsonl  # noqa: E402

VOCES = ["es_AR-daniela-high", "es_MX-claude-high"]
SALIDA = DATOS / "transcripciones"


def telefono(wav: bytes) -> bytes:
    return subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-af", "highpass=f=300,lowpass=f=3400",
         "-ar", "8000", "-ac", "1", "-c:a", "pcm_mulaw", "-f", "wav", "pipe:1"],
        input=wav, capture_output=True, check=True).stdout


def decir(piper: PiperVoice, texto: str) -> bytes:
    """WAV con el texto dicho; si no hay nada que decir («...»), un segundo de silencio."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(piper.config.sample_rate)
        piper.synthesize_wav(texto, w, set_wav_format=False)
        if w.getnframes() == 0:
            w.writeframes(bytes(2 * piper.config.sample_rate))
    return buf.getvalue()


def palabras(texto: str) -> list[str]:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9ñ ]", " ", t).split()


def distancia(a: list[str], b: list[str]) -> int:
    fila = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previa, fila[0] = fila[0], i
        for j, y in enumerate(b, 1):
            previa, fila[j] = fila[j], min(fila[j] + 1, fila[j - 1] + 1, previa + (x != y))
    return fila[-1]


def main() -> int:
    nombres = sys.argv[1:] or ["small"]
    ids = {f["id"] for f in cargar_dataset() if f["conjunto"] == "prueba"}
    conversaciones = [c for c in leer_jsonl(DATOS / "conversaciones.jsonl") if c["id"] in ids]
    voces = [PiperVoice.load(str(voz.MODELOS / "voces" / f"{v}.onnx")) for v in VOCES]

    # El audio se genera una vez y sirve para todos los modelos.
    audios = {}
    for c in conversaciones:
        piper = voces[int(hashlib.sha1(c["id"].encode()).hexdigest(), 16) % len(voces)]
        audios[c["id"]] = [telefono(decir(piper, t)) for t in c["turnos"]]
    print(f"{len(conversaciones)} conversaciones, {sum(map(len, audios.values()))} turnos sintetizados",
          flush=True)

    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre in nombres:
        ruta = voz.MODELOS / "whisper" / nombre
        modelo = voz.cargar_whisper(str(ruta) if ruta.is_dir() else nombre)
        errores = total = 0
        inicio = time.time()
        with (SALIDA / f"prueba_{nombre.removesuffix('-int8')}.jsonl").open("w", encoding="utf-8") as f:
            for c in conversaciones:
                turnos = [voz.transcribir_con_confianza(a, None, modelo=modelo).texto for a in audios[c["id"]]]
                texto = " ".join(t for t in turnos if t)
                ref = palabras(" ".join(c["turnos"]))
                errores += distancia(ref, palabras(texto))
                total += len(ref)
                f.write(json.dumps({"id": c["id"], "texto": texto, "turnos": turnos}, ensure_ascii=False) + "\n")
        print(f"{nombre}: WER {errores / total:.1%} ({errores} de {total} palabras), "
              f"{time.time() - inicio:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
