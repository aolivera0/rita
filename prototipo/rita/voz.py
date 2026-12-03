"""Voz a texto (faster-whisper) y texto a voz (Piper), los dos en CPU."""

from __future__ import annotations

import contextlib
import io
import os
import threading
import wave
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
MODELOS = RAIZ / "modelos"

WHISPER = os.environ.get("WHISPER_MODEL", "small")
VOZ = os.environ.get("PIPER_VOICE", "es_MX-claude-high")
# Contexto para Whisper: respuestas típicas a lo que Rita acaba de preguntar. Sirve sobre
# todo con frases cortas («con Lina»), que sin contexto son muy ambiguas por teléfono. Son
# ejemplos y no la pregunta: si se le da la pregunta, a veces la repite como si la oyera.
CONTEXTOS = {
    "nombre": ("Con Lina. Con Andrea. Habla Carlos. Con Diana, Camila, Laura, Natalia, Marcela, "
               "Paola, Carolina, Luz Dary, Sandra, Juan Felipe, Andrés, Diego, Jorge, Luis, "
               "Santiago, Camilo, Julián, Wilson, Yesid, Edwin."),
    "entidad": ("De Bancolombia. De Davivienda, Banco de Bogotá, Claro, Movistar, Tigo, la EPS Sura, "
                "Sanitas, Compensar, Rappi, la clínica, el consultorio, la universidad, la empresa, "
                "el área de cartera."),
    "motivo": ("Es para confirmar un pedido. Por una cuota atrasada. Lo llamo para ofrecerle un "
               "seguro. Para una entrevista de trabajo."),
}
CONTEXTO = ("Llamada telefónica en español de Colombia. Buenas tardes, le habla Andrea, "
            "de la empresa. Lo llamo para confirmar.")

# Whisper siempre procesa 30 s; con una frase corta, casi todo es relleno. Recortarlo a 15 s
# deja correr el modelo `small` en un tiempo parecido al de `base`.
VENTANA_S = 15
HOLGURA_S = 1

_lock = threading.Lock()
_whisper = None
_piper = None


def cargar_whisper(nombre: str):
    from faster_whisper import WhisperModel
    return WhisperModel(nombre, device="cpu", compute_type="int8",
                        download_root=str(MODELOS / "whisper"))


def _modelo_whisper():
    global _whisper
    if _whisper is None:
        _whisper = cargar_whisper(WHISPER)
    return _whisper


def _voz_piper():
    global _piper
    if _piper is None:
        from piper import PiperVoice
        _piper = PiperVoice.load(str(MODELOS / "voces" / f"{VOZ}.onnx"))
    return _piper


def precargar() -> None:
    _modelo_whisper()
    _voz_piper()


def transcribir(audio: bytes, pregunta: str | None = None) -> str:
    return transcribir_con_confianza(audio, pregunta)[0]


def transcribir_con_confianza(audio: bytes, pregunta: str | None = None, modelo=None,
                              ventana_s: int = VENTANA_S) -> tuple[str, float]:
    """Texto de un WAV (o cualquier formato que entienda ffmpeg) y qué tan seguro está Whisper.

    `pregunta` es el dato que Rita acaba de pedir: nombre, entidad o motivo. La confianza es
    el logaritmo de la probabilidad promedio: cerca de 0, seguro; bajo -0,7, adivinando.
    """
    from faster_whisper.audio import decode_audio
    muestras = decode_audio(io.BytesIO(audio), sampling_rate=16000)
    contexto = CONTEXTOS.get(pregunta or "", CONTEXTO)
    # Otro modelo (el de la revisión) no espera al de la llamada.
    with _lock if modelo is None else contextlib.nullcontext():
        modelo = modelo or _modelo_whisper()
        if len(muestras) <= (ventana_s - HOLGURA_S) * 16000:
            return _transcribir_corto(modelo, muestras, contexto, ventana_s)
        segmentos, _ = modelo.transcribe(
            muestras, language="es", beam_size=5, vad_filter=True,
            condition_on_previous_text=False, initial_prompt=contexto,
        )
        segmentos = list(segmentos)
        texto = " ".join(s.text.strip() for s in segmentos).strip()
        return texto, min((s.avg_logprob for s in segmentos), default=0.0)


def _transcribir_corto(m, muestras: np.ndarray, contexto: str, ventana_s: int) -> tuple[str, float]:
    from faster_whisper.audio import pad_or_trim
    from faster_whisper.tokenizer import Tokenizer
    from faster_whisper.vad import get_speech_timestamps
    if not get_speech_timestamps(muestras):
        return "", 0.0  # sin voz, Whisper inventa frases
    tok = Tokenizer(m.hf_tokenizer, True, task="transcribe", language="es")
    rasgos = pad_or_trim(m.feature_extractor(muestras), ventana_s * 100)
    indicacion = m.get_prompt(tok, tok.encode(" " + contexto), without_timestamps=True)
    # Nadie dice más de unas 6 palabras por segundo: un tope corta las repeticiones sin fin.
    tope = len(indicacion) + 12 + int(len(muestras) / 16000 * 12)
    r = m.model.generate(m.encode(rasgos), [indicacion], beam_size=5, suppress_blank=True,
                         max_length=min(tope, 440), return_scores=True,
                         return_no_speech_prob=True)[0]
    if r.no_speech_prob > 0.6 and r.scores[0] < -1.0:
        return "", 0.0
    return tok.decode(r.sequences_ids[0]).strip(), float(r.scores[0])


def sintetizar(texto: str) -> bytes:
    """Devuelve un WAV con la frase dicha por la voz de Rita."""
    buf = io.BytesIO()
    with _lock, wave.open(buf, "wb") as w:
        _voz_piper().synthesize_wav(texto, w)
    return buf.getvalue()
