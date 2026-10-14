"""Ejecución de acciones sobre el escritorio.

Cada *handler* definido aquí corresponde a una intención (ver
`data/intents.json`) o a una acción devuelta por el LLM. `dispatch()` recibe un
`Intent` y devuelve un `Result` con el mensaje que se mostrará al usuario.

Toda la interacción con el compositor pasa por `hyprctl`, y con Omarchy por el
comando `omarchy`. En Hyprland 0.56+ los dispatchers se escriben en Lua, por
ejemplo:  hyprctl dispatch 'hl.dsp.window.close()'
"""
from __future__ import annotations

import json
import shutil
import time
import urllib.parse
from dataclasses import dataclass

from . import config, overlay, spotify, util
from .nlu import Intent, es_number


@dataclass
class Result:
    ok: bool
    message: str


# --- Aplicaciones conocidas ------------------------------------------------

APP_ALIASES = {
    "navegador": "chromium",
    "navegador web": "chromium",
    "chrome": "chromium",
    "google chrome": "chromium",
    "chromium": "chromium",
    "google": "chromium",
    "terminal": "alacritty",
    "consola": "alacritty",
    "alacritty": "alacritty",
    "kitty": "kitty",
    "foot": "foot",
    "archivos": "nautilus",
    "explorador": "nautilus",
    "explorador de archivos": "nautilus",
    "gestor de archivos": "nautilus",
    "nautilus": "nautilus",
    "editor": "code",
    "editor de codigo": "code",
    "codigo": "code",
    "code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "libreoffice": "libreoffice",
    "office": "libreoffice",
    "video": "mpv",
    "reproductor de video": "mpv",
    "mpv": "mpv",
    "calculadora": "gnome-calculator",
}

SITES = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "correo": "https://mail.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "chatgpt": "https://chat.openai.com",
    "wikipedia": "https://es.wikipedia.org",
    "twitter": "https://twitter.com",
    "x": "https://x.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "twitch": "https://www.twitch.tv",
    "netflix": "https://www.netflix.com",
    "reddit": "https://www.reddit.com",
    "maps": "https://maps.google.com",
}

# Comandos que nunca ejecutaremos aunque el LLM los proponga.
_DANGEROUS = ("rm -rf /", "mkfs", ":(){", "dd if=", "> /dev/sda", "chmod -R 777 /")


# --- Ayudas internas -------------------------------------------------------

def _hypr(*args: str):
    return util.run([config.HYPRCTL, *args], timeout=6)


def _hypr_dispatch(expression: str) -> Result:
    result = _hypr("dispatch", expression)
    ok = result.returncode == 0 and "error" not in (result.stdout or "").lower()
    return Result(ok, (result.stdout or "").strip())


def _clients() -> list[dict]:
    result = util.run([config.HYPRCTL, "-j", "clients"], timeout=6)
    try:
        return json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return []


def _open_url(url: str) -> Result:
    util.spawn(["xdg-open", url])
    return Result(True, f"Abriendo {url}")


# --- Handlers --------------------------------------------------------------

def h_browser(_arg: str = "") -> Result:
    util.launch_app([config.CHROMIUM])
    return Result(True, "Abriendo el navegador")


def h_terminal(_arg: str = "") -> Result:
    if shutil.which("alacritty"):
        util.launch_app(["alacritty"])
        return Result(True, "Abriendo la terminal")
    return Result(False, "No encontré ninguna terminal")


def h_files(_arg: str = "") -> Result:
    if shutil.which("nautilus"):
        util.launch_app(["nautilus"])
        return Result(True, "Abriendo los archivos")
    return Result(False, "No encontré el gestor de archivos")


def h_app(name: str) -> Result:
    name = (name or "").strip().lower()
    if not name:
        return Result(False, "No especificaste qué aplicación abrir")

    command = APP_ALIASES.get(name, name)
    if not shutil.which(command):
        # Quizá el nombre ya era un comando válido con ruta.
        if shutil.which(name):
            command = name
        else:
            return Result(False, f"No encontré la aplicación «{name}»")

    util.launch_app([command])
    return Result(True, f"Abriendo {name}")


def h_url(site: str) -> Result:
    site = (site or "").strip().lower()
    url = SITES.get(site)
    if not url:
        if site.startswith("http"):
            url = site
        else:
            url = f"https://{site}"
    return _open_url(url)


def h_search_google(query: str) -> Result:
    if not query:
        return Result(False, "¿Qué querés buscar en Google?")
    return _open_url("https://www.google.com/search?q=" + urllib.parse.quote_plus(query))


def h_search_youtube(query: str) -> Result:
    if not query:
        return Result(False, "¿Qué querés buscar en YouTube?")
    return _open_url("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query))


def h_close_window(_arg: str = "") -> Result:
    if not _clients():
        return Result(False, "No hay ninguna ventana abierta")
    result = _hypr_dispatch("hl.dsp.window.close()")
    return Result(result.ok, "Cerrando la ventana" if result.ok else "No pude cerrar la ventana")


def h_close_all(_arg: str = "") -> Result:
    """Cierra todas las ventanas de forma ordenada.

    Cerramos siempre la ventana enfocada: al hacerlo, Hyprland enfoca la
    siguiente, así recorremos todas. Si el conteo deja de bajar tres veces
    seguidas (alguna app pide confirmación) nos detenemos.
    """
    before = len(_clients())
    if before == 0:
        return Result(False, "No hay ninguna ventana abierta")

    stalls = 0
    previous = before
    while True:
        if not _clients():
            break
        _hypr_dispatch("hl.dsp.window.close()")
        time.sleep(0.12)
        current = len(_clients())
        if current < previous:
            stalls = 0
        else:
            stalls += 1
            if stalls >= 3:
                break
        previous = current

    remaining = len(_clients())
    if remaining == 0:
        return Result(True, "Listo, cerré todas las ventanas")
    if remaining < before:
        return Result(True, f"Cerré {before - remaining} ventanas; {remaining} quedaron pendientes")
    return Result(False, "Algunas ventanas no respondieron al cierre")


def h_workspace(arg: str) -> Result:
    number = es_number(arg)
    if number is None:
        return Result(False, "No entendí a qué escritorio ir")
    result = _hypr_dispatch(f"hl.dsp.focus({{ workspace = {number} }})")
    return Result(result.ok, f"Yendo al escritorio {number}")


def h_move_workspace(arg: str) -> Result:
    number = es_number(arg)
    if number is None:
        return Result(False, "No entendí a qué escritorio mover la ventana")
    if not _clients():
        return Result(False, "No hay ninguna ventana para mover")
    result = _hypr_dispatch(f"hl.dsp.window.move({{ workspace = {number} }})")
    return Result(result.ok, f"Moví la ventana al escritorio {number}")


def h_volume(direction: str) -> Result:
    step = {"up": "+5", "down": "-5", "mute": "mute-toggle"}[direction]
    util.run([config.OMARCHY, "audio", "output", "volume", step], timeout=6)
    return Result(True, {"up": "Subiendo el volumen", "down": "Bajando el volumen",
                         "mute": "Silenciando el audio"}[direction])


def h_brightness(direction: str) -> Result:
    if not config.BRIGHTNESSCTL:
        return Result(False, "No tengo control de brillo en este equipo")
    value = "5%+" if direction == "up" else "5%-"
    util.run([config.BRIGHTNESSCTL, "-e4", "-n2", "set", value], timeout=6)
    return Result(True, "Ajustando el brillo")


def h_lock(_arg: str = "") -> Result:
    util.run([config.OMARCHY, "system", "lock"], timeout=6)
    return Result(True, "Bloqueando la pantalla")


def h_screenshot(_arg: str = "") -> Result:
    # `fullscreen` captura el monitor enfocado sin interacción (el modo por
    # defecto, `smart`, abriría un selector de región y dejaría a BLOO colgado).
    util.spawn([config.OMARCHY, "screenshot", "fullscreen"])
    return Result(True, "Captura guardada y copiada al portapapeles")


# --- Spotify ---------------------------------------------------------------

_GENERIC_MUSIC = {"", "musica", "algo", "una cancion", "cancion", "la cancion", "musica en spotify"}


def _spotify_type_search(query: str) -> bool:
    """Best-effort: escribe la búsqueda en el reproductor del plugin."""
    if not shutil.which("wtype"):
        return False
    # En el reproductor, '/' enfoca el buscador.
    util.run(["wtype", "-k", "slash"], timeout=5)
    time.sleep(0.25)
    util.run(["wtype", "-s", "40", query], timeout=8)
    time.sleep(0.15)
    util.run(["wtype", "-k", "Return"], timeout=5)
    return True


_SPOTIFY_WEB = "https://open.spotify.com"


def _spotify_web(query: str = "") -> Result:
    """Respaldo cuando el backend local no puede reproducir.

    El backend del plugin usa librespot, que **no soporta cuentas gratuitas**
    (sólo Spotify Premium). En ese caso abrimos Spotify Web, que funciona con
    cualquier cuenta.
    """
    if query:
        url = f"{_SPOTIFY_WEB}/search/{urllib.parse.quote(query)}"
        util.spawn(["xdg-open", url])
        return Result(True, f"Abrí Spotify Web buscando «{query}»")
    util.spawn(["xdg-open", _SPOTIFY_WEB])
    return Result(True, "Abrí Spotify Web (la reproducción local requiere Premium)")


def h_spotify_play(arg: str = "") -> Result:
    if arg and arg.strip().lower() not in _GENERIC_MUSIC:
        return h_spotify_search(arg)
    try:
        spotify.start_music()
        return Result(True, "Reproduciendo música en Spotify")
    except spotify.SpotifyError:
        return _spotify_web()


def h_spotify_search(query: str) -> Result:
    query = (query or "").strip()
    if query.lower() in _GENERIC_MUSIC:
        return h_spotify_play("")

    if spotify.ensure_running():
        util.spawn(config.SPOTIFY_TOGGLE_CMD)  # abre el reproductor del plugin
        time.sleep(1.0)
        if _spotify_type_search(query):
            return Result(True, f"Buscando «{query}» en Spotify")
        return Result(True, f"Abrí Spotify; buscá «{query}» y dale play")
    return _spotify_web(query)


def _mpris_spotify_player() -> str | None:
    """Devuelve el nombre de un reproductor MPRIS de Spotify, si lo hay.

    Evita controlar reproductores ajenos (p. ej. la sesión multimedia de
    Chromium/YouTube) cuando enviamos un comando de Spotify.
    """
    result = util.run([config.PLAYERCTL, "-l"], timeout=5)
    for name in (result.stdout or "").splitlines():
        if "spotify" in name.lower():
            return name.strip()
    return None


def h_spotify_transport(command: str) -> Result:
    actions = {
        "play": (spotify.play, "Reanudando Spotify"),
        "pause": (spotify.pause, "Pausando la música"),
        "toggle": (spotify.toggle, "Alternando la reproducción"),
        "next": (spotify.next_track, "Siguiente canción"),
        "previous": (spotify.previous_track, "Canción anterior"),
        "stop": (spotify.stop, "Deteniendo la música"),
    }
    if command not in actions:
        return Result(False, f"Comando de Spotify desconocido: {command}")
    func, message = actions[command]
    try:
        func()
        return Result(True, message)
    except spotify.SpotifyError:
        # Respaldo: controlar sólo un reproductor MPRIS de Spotify (playerctl).
        fallback = {"play": "play", "pause": "pause", "toggle": "play-pause",
                    "next": "next", "previous": "previous", "stop": "stop"}[command]
        player = _mpris_spotify_player()
        if player:
            result = util.run([config.PLAYERCTL, "-p", player, fallback], timeout=5)
            if result.returncode == 0:
                return Result(True, message)
        return Result(False, "No hay ningún reproductor de Spotify activo")


def h_media(command: str) -> Result:
    command = (command or "play-pause").strip()
    if command not in ("play-pause", "next", "previous", "stop"):
        command = "play-pause"
    util.run([config.PLAYERCTL, command], timeout=5)
    return Result(True, "Hecho")


# --- Comando libre (LLM) ---------------------------------------------------

def h_run(command: str) -> Result:
    command = (command or "").strip()
    if not command:
        return Result(False, "No recibí ningún comando")
    lowered = command.lower()
    if any(bad in lowered for bad in _DANGEROUS):
        util.log(f"Comando bloqueado por seguridad: {command}", "WARN")
        return Result(False, "Bloqueé ese comando por seguridad")
    util.log(f"Ejecutando comando libre: {command}")
    util.spawn(["bash", "-lc", command])
    return Result(True, "Ejecutado")


# --- Avatar (overlay) ------------------------------------------------------

def h_overlay_hide(_arg: str = "") -> Result:
    overlay.disable()
    return Result(True, "Listo, me oculté")


def h_overlay_show(_arg: str = "") -> Result:
    overlay.ensure_running()
    overlay.enable()
    overlay.show("speaking", "¡Aquí estoy!")
    return Result(True, "¡Aquí estoy!")


# --- Despacho --------------------------------------------------------------

def dispatch(intent: Intent) -> Result:
    """Ejecuta la acción asociada a una intención."""
    handler = intent.handler
    arg = intent.arg

    if handler == "browser":
        return h_browser()
    if handler == "terminal":
        return h_terminal()
    if handler == "files":
        return h_files()
    if handler == "app":
        return h_app(arg)
    if handler == "url":
        return h_url(arg)
    if handler == "search_google":
        return h_search_google(arg)
    if handler == "search_youtube":
        return h_search_youtube(arg)
    if handler == "close_window":
        return h_close_window()
    if handler == "close_all":
        return h_close_all()
    if handler == "workspace":
        return h_workspace(arg)
    if handler == "move_workspace":
        return h_move_workspace(arg)
    if handler == "volume_up":
        return h_volume("up")
    if handler == "volume_down":
        return h_volume("down")
    if handler == "volume_mute":
        return h_volume("mute")
    if handler == "brightness_up":
        return h_brightness("up")
    if handler == "brightness_down":
        return h_brightness("down")
    if handler == "lock":
        return h_lock()
    if handler == "screenshot":
        return h_screenshot()
    if handler == "spotify_play":
        return h_spotify_play(arg)
    if handler == "spotify_search":
        return h_spotify_search(arg)
    if handler == "spotify_pause":
        return h_spotify_transport("pause")
    if handler == "spotify_next":
        return h_spotify_transport("next")
    if handler == "spotify_previous":
        return h_spotify_transport("previous")
    if handler == "spotify_stop":
        return h_spotify_transport("stop")
    if handler == "spotify_cmd":
        return h_spotify_transport(arg.strip().lower())
    if handler == "media":
        return h_media(arg)
    if handler == "overlay_hide":
        return h_overlay_hide(arg)
    if handler == "overlay_show":
        return h_overlay_show(arg)
    if handler == "run":
        return h_run(arg)
    if handler == "reply":
        return Result(True, arg or "No entendí ese comando.")

    return Result(False, f"No sé ejecutar «{intent.name}»")
