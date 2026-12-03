"""Descarga la voz de Piper y el modelo de Whisper en ./modelos (unos 600 MB con Whisper small).

Con --revision también baja Whisper large-v3-turbo (814 MB), el que revisa la llamada al colgar.
"""

import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VOZ = os.environ.get("PIPER_VOICE", "es_MX-claude-high")
WHISPER = os.environ.get("WHISPER_MODEL", "small")

(RAIZ / "modelos" / "voces").mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, "-m", "piper.download_voices", "--download-dir",
                str(RAIZ / "modelos" / "voces"), VOZ], check=True)

from faster_whisper import WhisperModel  # noqa: E402

WhisperModel(WHISPER, device="cpu", compute_type="int8",
             download_root=str(RAIZ / "modelos" / "whisper"))
print(f"Listo: voz {VOZ} y Whisper {WHISPER} en {RAIZ / 'modelos'}")

if "--revision" in sys.argv:
    from huggingface_hub import snapshot_download

    # Pesos de OpenAI convertidos a int8 por un tercero; se fija la versión que se probó.
    destino = RAIZ / "modelos" / "whisper" / "large-v3-turbo-int8"
    snapshot_download("Zoont/faster-whisper-large-v3-turbo-int8-ct2",
                      revision="846f74797293e5f605d509a6ab5395a1f2f2874e", local_dir=str(destino),
                      allow_patterns=["*.bin", "*.json"])
    print(f"Listo: modelo de revisión en {destino}")
