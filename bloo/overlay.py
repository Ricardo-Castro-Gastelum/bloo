"""Control del overlay visual de BLOO (avatar en Quickshell).

El avatar es un proceso `qs` independiente que vigila un archivo JSON
(`~/.cache/bloo/overlay.json`). Para cambiar lo que se ve, escribimos ese
archivo; Quickshell lo detecta con `FileView { watchChanges: true }`.

    {"visible": true, "state": "listening", "caption": "Te escucho…"}

Estados: idle | listening | thinking | speaking | error
"""
from __future__ import annotations

import json
import os
import signal
import time

from . import config, util

_DEFAULT = {"visible": False, "state": "idle", "caption": ""}


def is_enabled() -> bool:
    """True si el avatar puede mostrarse (no está en modo oculto)."""
    return not config.OVERLAY_DISABLED.exists()


def set_enabled(enabled: bool) -> None:
    """Activa o desactiva el avatar de forma persistente."""
    util.ensure_dirs()
    try:
        if enabled:
            config.OVERLAY_DISABLED.unlink(missing_ok=True)
        else:
            config.OVERLAY_DISABLED.touch()
    except OSError as exc:
        util.log(f"No pude cambiar el estado del avatar: {exc}", "WARN")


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
    """Muestra el avatar en un estado con un texto opcional.

    Si el avatar está en modo oculto (`bloo hide`), no hace nada.
    """
    if not is_enabled():
        return
    _write({"visible": True, "state": state, "caption": caption})


def hide() -> None:
    """Oculta el avatar (el proceso sigue vivo, listo para el próximo comando)."""
    _write(_DEFAULT)


def disable() -> None:
    """Oculta el avatar y evita que vuelva a aparecer hasta reactivarlo."""
    set_enabled(False)
    hide()


def enable() -> None:
    """Reactiva el avatar para que vuelva a mostrarse con los comandos."""
    set_enabled(True)


def _overlay_pids() -> list[int]:
    """PIDs de los procesos `qs` que corren NUESTRO overlay."""
    marker = f"-p {config.QS_CONFIG_PATH}"
    pids: list[int] = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/cmdline", "rb") as fh:
                cmdline = fh.read().replace(b"\x00", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if ("qs " in cmdline or cmdline.startswith("qs")) and marker in cmdline:
            pids.append(int(entry))
    return pids


def stop() -> bool:
    """Apaga por completo el proceso del overlay (qs).

    Devuelve True si se detuvo alguno.
    """
    killed = False
    for pid in _overlay_pids():
        try:
            os.kill(pid, signal.SIGTERM)
            killed = True
        except OSError:
            pass
    return killed


def ping() -> bool:
    return is_running()
