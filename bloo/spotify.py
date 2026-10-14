"""Control de Spotify a través del plugin Omarchy Spotify.

El plugin expone un socket Unix con un protocolo JSON de línea por mensaje
(documentado en el repositorio del plugin como `BACKEND_PROTOCOL.md`):

    $XDG_RUNTIME_DIR/omarchy-spotify/backend.sock

Cada petición lleva un id propio y un comando aplanado:

    {"v": 1, "id": 7, "command": "play"}

Comandos v1 disponibles: hello, ping, get_state, activate, play, pause,
toggle, stop, next, previous, seek, set_volume, set_shuffle, set_repeat,
add_to_queue y load.

Si el socket no existe (el plugin no está corriendo), abrimos el reproductor
del plugin en el shell de Omarchy y reintentamos.
"""
from __future__ import annotations

import json
import socket
import time

from . import config, util


class SpotifyError(RuntimeError):
    """El backend de Spotify no respondió o rechazó el comando."""


_next_id = 1


def _rpc(command: str, *, timeout: float = 3.0, **fields):
    """Envía un comando por el socket y devuelve el `result` de la respuesta."""
    global _next_id
    _next_id = (_next_id % 2_000_000_000) + 1

    if not config.SPOTIFY_SOCKET.exists():
        raise SpotifyError("El backend de Spotify no está activo todavía.")

    payload = {"v": 1, "id": _next_id, "command": command}
    payload.update(fields)

    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(config.SPOTIFY_SOCKET))
            sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))

            # El servidor primero envía un snapshot de estado (tipo "event");
            # esperamos hasta encontrar la "response" que corresponde a nuestro id.
            buffer = b""
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    chunk = sock.recv(65536)
                except socket.timeout:
                    break
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    message = json.loads(line.decode("utf-8"))
                    if message.get("type") == "response" and message.get("id") == payload["id"]:
                        if not message.get("ok", True):
                            error = message.get("error") or {}
                            raise SpotifyError(
                                error.get("message") or message.get("message") or "Error de Spotify"
                            )
                        return message.get("result", {})
    except (OSError, json.JSONDecodeError) as exc:
        raise SpotifyError(f"No pude hablar con Spotify: {exc}") from exc

    raise SpotifyError("Spotify no respondió a tiempo.")


def ensure_running(wait: float = 2.5) -> bool:
    """Asegura que el backend de Spotify esté vivo; si no, abre el plugin.

    Devuelve True si el socket está disponible.
    """
    if config.SPOTIFY_SOCKET.exists():
        return True
    # Abre/activa el reproductor del plugin en el shell de Omarchy.
    util.spawn(config.SPOTIFY_TOGGLE_CMD)
    deadline = time.time() + wait
    while time.time() < deadline:
        if config.SPOTIFY_SOCKET.exists():
            return True
        time.sleep(0.15)
    return config.SPOTIFY_SOCKET.exists()


def activate() -> None:
    """Convierte esta computadora en el dispositivo de reproducción activo."""
    _rpc("activate", timeout=6.0)


def play() -> None:
    _rpc("play")


def pause() -> None:
    _rpc("pause")


def toggle() -> None:
    _rpc("toggle")


def stop() -> None:
    _rpc("stop")


def next_track() -> None:
    _rpc("next")


def previous_track() -> None:
    _rpc("previous")


def set_volume_percent(percent: int) -> None:
    """Ajusta el volumen nativo de Connect (0-100 -> 0-65535)."""
    value = max(0, min(100, int(percent)))
    _rpc("set_volume", value=round(value / 100 * 65535))


def start_music() -> None:
    """Arranca la reproducción: activa el dispositivo y da play.

    Si el backend no está listo, abre el reproductor del plugin para que el
    usuario pueda elegir qué escuchar.
    """
    if not ensure_running():
        raise SpotifyError(
            "Abrí el reproductor de Spotify; inicia sesión o elige una canción."
        )
    try:
        activate()
        play()
    except SpotifyError:
        # Puede que no haya nada cargado: deja el reproductor a la vista.
        util.spawn(config.SPOTIFY_TOGGLE_CMD)
        raise
