"""Transcripción de voz a texto con whisper.cpp (whisper-cli).

No usamos ninguna librería de Python: llamamos al binario `whisper-cli` con
el modelo GGML local (por defecto `ggml-base.bin`, multilingüe).
"""
from __future__ import annotations

import re

from . import config, util

# Whisper "alucina" frases completas cuando el audio está en silencio o es
# ruido. Estas son las más comunes en español; las descartamos.
_HALLUCINATIONS = (
    "subtitulos realizados por",
    "subtitulos por",
    "amara.org",
    "gracias por ver el video",
    "gracias por ver el vídeo",
    "no olvides suscribirte",
    "suscribete al canal",
    "www.",
    "www",
    "musica",
    "música",
)

# Prompt inicial con el vocabulario de BLOO: sesga al decodificador hacia las
# palabras que realmente usamos, reduciendo errores como «cierra» → «sierra».
_COMMAND_PROMPT = (
    "Asistente BLOO. Comandos: abre el navegador, abre la terminal, abre youtube, "
    "cierra la ventana, cierra todo, reproduce música en Spotify, pausa la música, "
    "siguiente canción, sube el volumen, baja el volumen, silencia el audio, "
    "ve al escritorio, bloquea la pantalla, toma una captura."
)

# Frases cortas que suelen ser ruido y no un comando real.
_NOISE = {"", ".", "..", "...", "si", "sí", "no", "eh", "ah", "uh", "mm", "mmm", "gracias"}


def _clean(raw: str) -> str:
    text = raw.strip()
    # Quita timestamps y anotaciones tipo [BLANK_AUDIO], (música), etc.
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"^\s*\d{2}:\d{2}.*$", " ", text, flags=re.MULTILINE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def transcribe(wav_path) -> str:
    """Devuelve el texto reconocido (o cadena vacía si no hay voz útil)."""
    cmd = [
        config.WHISPER_CLI,
        "-m", str(config.MODEL_PATH),
        "-f", str(wav_path),
        "-l", config.WHISPER_LANG,
        "-t", str(config.WHISPER_THREADS),
        "-nt",   # sin timestamps
        "-np",   # sin prints (sólo el resultado)
        "--suppress-nst",  # suprime tokens de no-habla
        "--prompt", _COMMAND_PROMPT,
    ]
    result = util.run(cmd, timeout=120)

    if result.returncode != 0 and not result.stdout.strip():
        util.log(f"whisper-cli falló: {result.stderr.strip()[:200]}", "ERROR")
        return ""

    text = _clean(result.stdout)

    lowered = text.lower()
    if any(token in lowered for token in _HALLUCINATIONS):
        util.log(f"Descarto posible alucinación: {text!r}")
        return ""
    if lowered in _NOISE:
        util.log(f"Descarto ruido: {text!r}")
        return ""
    # Un único carácter (p. ej. «y», «a») casi siempre es ruido del STT.
    if len(lowered.strip(" .,!¡¿?¿")) < 2:
        util.log(f"Descarto ruido (demasiado corto): {text!r}")
        return ""

    util.log(f"Transcripción: {text!r}")
    return text
