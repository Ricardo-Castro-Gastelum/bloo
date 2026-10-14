"""Control del overlay visual de BLOO (avatar en Quickshell).

El avatar es un proceso `qs` independiente que vigila un archivo JSON
(`~/.cache/bloo/overlay.json`). Para cambiar lo que se ve, escribimos ese
archivo; Quickshell lo detecta con `FileView { watchChanges: true }`.

    {"visible": true, "state": "listening", "caption": "Te escucho…"}

Estados: idle | listening | thinking | speaking | error
"""
from __future__ import annotations

import json
import time

from . import config, util

_DEFAULT = {"visible": False, "state": "idle", "caption": ""}


def _write(payload: dict) -> None:
    util.ensure_dirs()
    try:
        # Escritura directa (no atómica) para que el watcher de QML detecte
        # el cambio de contenido en el mismo inodo.
        config.OVERLAY_FILE.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
    except OSError as exc:
        util.log(f"No pude escribir el estado del overlay: {exc}", "WARN")


def is_running() -> bool:
    result = util.run(
        [config.QS, "ipc", "-p", config.QS_CONFIG_PATH,
         "call", config.IPC_TARGET, "ping"],
        timeout=2,
    )
    return "ok" in (result.stdout or "")


def ensure_running(wait: float = 3.0) -> bool:
    """Arranca el overlay si no está corriendo. No crea instancias duplicadas."""
    _write(_DEFAULT)  # el archivo debe existir antes de arrancar Quickshell
    if is_running():
        return True
    # `-n` (no-duplicate) + `-d` (daemonize): arranca sólo si hace falta.
    util.spawn([config.QS, "-n", "-d", "-p", config.QS_CONFIG_PATH])
    deadline = time.time() + wait
    while time.time() < deadline:
        if is_running():
            return True
        time.sleep(0.15)
    util.log("El overlay de Quickshell no respondió (¿qs instalado?)", "WARN")
    return False


def show(state: str, caption: str = "") -> None:
    """Muestra el avatar en un estado con un texto opcional."""
    _write({"visible": True, "state": state, "caption": caption})


def hide() -> None:
    _write(_DEFAULT)


def ping() -> bool:
    return is_running()
