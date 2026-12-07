"""Voz a texto (faster-whisper) y texto a voz (Piper), los dos en CPU."""

from __future__ import annotations

import contextlib
import difflib
import io
import os
import re
import threading
import unicodedata
import wave
from pathlib import Path
from typing import NamedTuple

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

# Una frase es «dudosa» si Whisper estaba adivinando o si usó un nombre de la lista de
# contexto que no aparece al transcribirla sin esa lista: con audio malo, Whisper tiende a
# copiar el primer ejemplo («De Bancolombia» cuando dijeron «De Movistar»). Medido con 62
# frases (56 sintéticas con calidad de teléfono y 6 llamadas reales) y el modelo `small`:
# marca las 3 copias, 14 de los 30 errores y 2 de las 32 frases bien entendidas. Solo con
# la confianza: 2 copias, 13 errores y 2 bien entendidas. Mirar la copia cuesta otras dos
# decodificaciones (~1 s con `small`), así que en vivo no se hace; sí en la revisión.
CONFIANZA_DUDOSA = -0.5
PARECIDO_MIN = 0.5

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


class Transcripcion(NamedTuple):
    texto: str
    confianza: float  # logaritmo de la probabilidad promedio: cerca de 0, seguro
    copiado: str | None = None  # término de la lista de contexto que solo sale con la lista

    @property
    def dudosa(self) -> bool:
        return bool(self.texto) and (self.confianza < CONFIANZA_DUDOSA or self.copiado is not None)


def transcribir(audio: bytes, pregunta: str | None = None) -> str:
    return transcribir_con_confianza(audio, pregunta).texto


def transcribir_con_confianza(audio: bytes, pregunta: str | None = None, modelo=None,
                              ventana_s: int = VENTANA_S, mirar_copia: bool = False
                              ) -> Transcripcion:
    """Texto de un WAV (o cualquier formato que entienda ffmpeg) y qué tan seguro está Whisper.

    `pregunta` es el dato que Rita acaba de pedir: nombre, entidad o motivo. La confianza es
    el logaritmo de la probabilidad promedio: cerca de 0, seguro; bajo -0,7, adivinando.
    Con `mirar_copia`, revisa además si el nombre o la entidad salieron de la lista.
    """
    from faster_whisper.audio import decode_audio
    muestras = decode_audio(io.BytesIO(audio), sampling_rate=16000)
    contexto = CONTEXTOS.get(pregunta or "", CONTEXTO)
    # Otro modelo (el de la revisión) no espera al de la llamada.
    with _lock if modelo is None else contextlib.nullcontext():
        modelo = modelo or _modelo_whisper()
        if len(muestras) <= (ventana_s - HOLGURA_S) * 16000:
            return _transcribir_corto(modelo, muestras, contexto, ventana_s,
                                      _terminos(pregunta) if mirar_copia else {})
        segmentos, _ = modelo.transcribe(
            muestras, language="es", beam_size=5, vad_filter=True,
            condition_on_previous_text=False, initial_prompt=contexto,
        )
        segmentos = list(segmentos)
        texto = " ".join(s.text.strip() for s in segmentos).strip()
        return Transcripcion(texto, min((s.avg_logprob for s in segmentos), default=0.0))


def _normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z ]", " ", t).split())


def _terminos(pregunta: str | None) -> dict[str, str]:
    """Los nombres de la lista de contexto, sin «Con», «De», «la»…: normalizado → original."""
    if pregunta not in ("nombre", "entidad"):
        return {}
    t = re.sub(r"\b(Con|Habla|De|Del|la|el)\b", "", CONTEXTOS[pregunta])
    return {_normalizar(x): x.strip() for x in re.split(r"[.,]", t) if x.strip()}


def _parecido(termino: str, texto: str) -> float:
    """Qué tanto se parece el término al trozo más parecido del texto (0 a 1)."""
    palabras, n, mejor = texto.split(), len(termino.split()), 0.0
    for i in range(len(palabras)):
        for k in (n - 1, n, n + 1):
            if k > 0:
                trozo = " ".join(palabras[i:i + k])
                mejor = max(mejor, difflib.SequenceMatcher(None, termino, trozo).ratio())
    return mejor


def _transcribir_corto(m, muestras: np.ndarray, contexto: str, ventana_s: int,
                       terminos: dict[str, str]) -> Transcripcion:
    from faster_whisper.audio import pad_or_trim
    from faster_whisper.tokenizer import Tokenizer
    from faster_whisper.vad import get_speech_timestamps
    if not get_speech_timestamps(muestras):
        return Transcripcion("", 0.0)  # sin voz, Whisper inventa frases
    tok = Tokenizer(m.hf_tokenizer, True, task="transcribe", language="es")
    rasgos = pad_or_trim(m.feature_extractor(muestras), ventana_s * 100)
    codificado = m.encode(rasgos)

    def generar(contexto: str | None):
        indicacion = m.get_prompt(tok, tok.encode(" " + contexto) if contexto else [],
                                  without_timestamps=True)
        # Nadie dice más de unas 6 palabras por segundo: un tope corta las repeticiones sin fin.
        tope = len(indicacion) + 12 + int(len(muestras) / 16000 * 12)
        return m.model.generate(codificado, [indicacion], beam_size=5, suppress_blank=True,
                                max_length=min(tope, 440), return_scores=True,
                                return_no_speech_prob=True)[0]

    r = generar(contexto)
    if r.no_speech_prob > 0.6 and r.scores[0] < -1.0:
        return Transcripcion("", 0.0)
    texto = tok.decode(r.sequences_ids[0]).strip()
    # ¿Usó un nombre de la lista? Entonces se decodifica otra vez sin ella (el audio ya está
    # codificado: solo cuesta el decodificador) y se mira si el nombre sigue ahí.
    plano = _normalizar(texto)
    usados = [t for t in terminos if re.search(rf"\b{t}\b", plano)]
    copiado = None
    if usados:
        sin_lista = [_normalizar(tok.decode(generar(c).sequences_ids[0])) for c in (CONTEXTO, None)]
        copiado = next((terminos[t] for t in usados
                        if max(_parecido(t, a) for a in sin_lista) < PARECIDO_MIN), None)
    return Transcripcion(texto, float(r.scores[0]), copiado)


def sintetizar(texto: str) -> bytes:
    """Devuelve un WAV con la frase dicha por la voz de Rita."""
    buf = io.BytesIO()
    with _lock, wave.open(buf, "wb") as w:
        _voz_piper().synthesize_wav(texto, w)
    return buf.getvalue()
