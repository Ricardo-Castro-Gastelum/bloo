"""Configuración global de BLOO.

Todos los paths, binarios y constantes ajustables viven aquí, para que el
resto del código no dependa de rutas escritas a mano. Cualquier valor puede
sobreescribirse con variables de entorno (ver más abajo).
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

# --- Raíz del repositorio -------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()


def _xdg(var: str, default: str) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else HOME / default


XDG_STATE = _xdg("XDG_STATE_HOME", ".local/state")
XDG_DATA = _xdg("XDG_DATA_HOME", ".local/share")
XDG_CACHE = _xdg("XDG_CACHE_HOME", ".cache")
XDG_RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")

# --- Directorios y archivos de BLOO --------------------------------------
STATE_DIR = XDG_STATE / "bloo"          # estado persistente y logs
CACHE_DIR = XDG_CACHE / "bloo"          # audio temporal y pidfiles
DATA_DIR = XDG_DATA / "bloo"            # datos descargables (modelos)
MODELS_DIR = DATA_DIR / "models"

PID_FILE = CACHE_DIR / "rec.pid"        # pid de pw-record en curso
SESSION_FILE = CACHE_DIR / "session"    # token de la sesión de grabación
REC_WAV = CACHE_DIR / "command.wav"     # última grabación
LOCK_FILE = CACHE_DIR / "handle.lock"   # evita procesar dos comandos a la vez
LOG_FILE = STATE_DIR / "bloo.log"
# El overlay Quickshell vigila este archivo para saber qué mostrar.
OVERLAY_FILE = CACHE_DIR / "overlay.json"
# Si este archivo existe, el avatar queda desactivado (no se muestra aunque
# ejecutes comandos) hasta que se vuelva a activar. Se controla con
# `bloo hide` / `bloo show` o diciendo "ocúltate" / "aparece".
OVERLAY_DISABLED = CACHE_DIR / "overlay_disabled"

# --- Modelo de reconocimiento de voz -------------------------------------
# Por defecto usamos el modelo "base" multilingual de whisper.cpp.
# Puedes apuntar a otro modelo con BLOO_MODEL=/ruta/ggml-small.bin
MODEL_PATH = Path(os.environ.get("BLOO_MODEL") or (MODELS_DIR / "ggml-base.bin"))
WHISPER_LANG = os.environ.get("BLOO_LANG") or "es"
WHISPER_THREADS = int(os.environ.get("BLOO_THREADS") or min(8, os.cpu_count() or 4))

# --- Audio -----------------------------------------------------------------
SAMPLE_RATE = 16000
CHANNELS = 1
# Si el usuario mantiene la tecla demasiado tiempo, cortamos por seguridad.
MAX_RECORD_SECONDS = int(os.environ.get("BLOO_MAX_SECONDS") or 20)
# Duración mínima de audio para considerar que hubo un comando.
MIN_RECORD_SECONDS = 0.35

# --- Overlay Quickshell ----------------------------------------------------
SHELL_DIR = REPO_ROOT / "shell"
# Ruta pasada a `qs -p` para arrancar/consultar el overlay.
QS_CONFIG_PATH = os.environ.get("BLOO_QS_PATH") or str(SHELL_DIR)
IPC_TARGET = "bloo"

# --- Modelo de lenguaje local (fallback) ----------------------------------
OLLAMA_URL = os.environ.get("OLLAMA_URL") or "http://localhost:11434/api/generate"
OLLAMA_MODEL = os.environ.get("BLOO_OLLAMA_MODEL") or "qwen2.5:3b"
OLLAMA_TIMEOUT = int(os.environ.get("BLOO_OLLAMA_TIMEOUT") or 60)

# --- Spotify (plugin Omarchy Spotify) -------------------------------------
SPOTIFY_SOCKET = XDG_RUNTIME / "omarchy-spotify" / "backend.sock"
SPOTIFY_PLUGIN_ID = "quickshell.spotify"
# Comando que abre/activa el reproductor del plugin en el shell de Omarchy.
# Documentado por el plugin: `omarchy shell quickshell.spotify.player togglePlayer`.
SPOTIFY_TOGGLE_CMD = ["omarchy", "shell", "-q", "quickshell.spotify.player", "togglePlayer"]

# --- Intenciones -----------------------------------------------------------
INTENTS_FILE = REPO_ROOT / "data" / "intents.json"

# --- Binarios del sistema --------------------------------------------------
def _bin(name: str, env: str | None = None, default: str | None = None) -> str:
    if env:
        override = os.environ.get(env)
        if override:
            return override
    return shutil.which(name) or default or name


WHISPER_CLI = _bin("whisper-cli", "BLOO_WHISPER")
PWRECORD = _bin("pw-record")
HYPRCTL = _bin("hyprctl")
NOTIFY = _bin("notify-send")
OMARCHY = _bin("omarchy")
QS = _bin("qs")
PLAYERCTL = _bin("playerctl")
BRIGHTNESSCTL = shutil.which("brightnessctl")
UWSM_APP = shutil.which("uwsm-app")
CHROMIUM = shutil.which("chromium") or "chromium"
