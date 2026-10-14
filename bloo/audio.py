"""Grabación de audio con pw-record (PipeWire).

Diseño "hold-to-talk":
  * start()  lanza `pw-record` en segundo plano y guarda su pid y el archivo.
  * stop()   envía SIGINT para que pw-record cierre el WAV con cabecera válida.

Cada grabación usa un archivo propio (`command-<token>.wav`) para que dos
comandos seguidos nunca se pisen. Si el audio es demasiado corto
(MIN_RECORD_SECONDS) se descarta.
"""
from __future__ import annotations

import os
import signal
import time
from pathlib import Path

from . import config, util


def _read_pid() -> int | None:
    try:
        return int(config.PID_FILE.read_text().strip())
    except (OSError, ValueError):
        return None


def _read_wav() -> Path | None:
    try:
        path = Path(config.SESSION_FILE.read_text().strip())
    except OSError:
        return None
    # Seguridad: sólo aceptamos archivos dentro de nuestro directorio de caché.
    if path.parent != config.CACHE_DIR:
        return None
    return path


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _clear() -> None:
    for path in (config.PID_FILE, config.SESSION_FILE):
        try:
            path.unlink()
        except OSError:
            pass


def _wav_seconds(path: Path) -> float:
    try:
        size = path.stat().st_size - 44  # cabecera WAV estándar
    except OSError:
        return 0.0
    if size <= 0:
        return 0.0
    bytes_per_second = config.SAMPLE_RATE * config.CHANNELS * 2  # s16
    return size / bytes_per_second


def is_recording() -> bool:
    pid = _read_pid()
    return bool(pid and _alive(pid))


def session_token() -> str | None:
    wav = _read_wav()
    if wav is None:
        return None
    # command-<token>.wav  ->  <token>
    return wav.stem.split("-", 1)[-1] if "-" in wav.stem else None


def start() -> bool:
    """Comienza a grabar. Devuelve False si ya había una grabación en curso."""
    if is_recording():
        return False

    util.ensure_dirs()
    token = str(int(time.time() * 1000))
    wav = config.CACHE_DIR / f"command-{token}.wav"
    config.SESSION_FILE.write_text(str(wav))

    proc = util.spawn([
        config.PWRECORD,
        "--rate", str(config.SAMPLE_RATE),
        "--channels", str(config.CHANNELS),
        "--format", "s16",
        str(wav),
    ])
    if proc is None:
        _clear()
        return False

    config.PID_FILE.write_text(str(proc.pid))
    util.log(f"Grabando (pid={proc.pid}) -> {wav.name}")
    return True


def stop() -> Path | None:
    """Detiene la grabación y devuelve el WAV si contiene audio suficiente."""
    pid = _read_pid()
    if pid is None:
        return None
    wav = _read_wav()

    try:
        os.kill(pid, signal.SIGINT)  # pw-record cierra el WAV ordenadamente
    except ProcessLookupError:
        pass

    for _ in range(50):
        if not _alive(pid):
            break
        time.sleep(0.04)
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    _clear()
    if wav is None:
        return None

    seconds = _wav_seconds(wav)
    util.log(f"Grabación detenida ({seconds:.2f}s)")
    if seconds < config.MIN_RECORD_SECONDS:
        return None
    return wav
