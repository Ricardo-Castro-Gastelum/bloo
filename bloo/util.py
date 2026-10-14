"""Utilidades compartidas: logging, ejecución de procesos y notificaciones."""
from __future__ import annotations

import datetime as _dt
import os
import subprocess
import sys

from . import config


def ensure_dirs() -> None:
    """Crea los directorios de datos/estado si no existen."""
    for directory in (config.STATE_DIR, config.CACHE_DIR, config.MODELS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def log(message: str, level: str = "INFO") -> None:
    """Escribe una línea en el log de BLOO (y por stderr si BLOO_DEBUG)."""
    ensure_dirs()
    stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{stamp} [{level}] {message}"
    try:
        with open(config.LOG_FILE, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass
    if os.environ.get("BLOO_DEBUG"):
        print(line, file=sys.stderr)


def run(cmd, timeout: float = 30, check: bool = False) -> subprocess.CompletedProcess:
    """Ejecuta un comando y captura su salida. Nunca lanza por fallos del binario."""
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=check
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as exc:
        log(f"Fallo al ejecutar {cmd!r}: {exc}", "WARN")
        return subprocess.CompletedProcess(cmd, 1, "", str(exc))


def spawn(cmd) -> subprocess.Popen | None:
    """Lanza un proceso en segundo plano, desacoplado de BLOO."""
    try:
        return subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        log(f"Fallo al lanzar {cmd!r}: {exc}", "WARN")
        return None


def launch_app(args: list[str]) -> subprocess.Popen | None:
    """Lanza una app gráfica integrándola en la sesión (uwsm-app si existe)."""
    if config.UWSM_APP:
        return spawn([config.UWSM_APP, "--", *args])
    return spawn(args)


def notify(
    title: str,
    body: str,
    urgency: str = "normal",
    icon: str = "audio-input-microphone",
    app: str = "BLOO",
) -> None:
    """Muestra una notificación de escritorio."""
    cmd = [config.NOTIFY, "-a", app, "-u", urgency]
    if icon:
        cmd += ["-i", icon]
    cmd += [title, body]
    spawn(cmd)
