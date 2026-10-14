"""Interfaz de línea de comandos de BLOO.

Subcomandos principales (los usan los atajos de Hyprland):

    bloo press       comienza a grabar (al presionar la tecla)
    bloo release     termina de grabar y procesa (al soltar)
    bloo ask "<frase>"   prueba una frase sin usar el micrófono
    bloo status      muestra el estado del asistente

Subcomandos internos: handle, _auto_release.
"""
from __future__ import annotations

import dataclasses
import json
import sys
import time

from . import audio, config, nlu, overlay, pipeline, spotify, util

# El ejecutable real vive en bin/bloo del repositorio.
BLOO_EXE = config.REPO_ROOT / "bin" / "bloo"

HELP = """\
BLOO — asistente de voz para Omarchy/Hyprland

Uso: bloo <comando> [args]

Comandos:
  press              Empieza a grabar (hold-to-talk).
  release            Detiene la grabación y ejecuta el comando.
  ask "<frase>"      Interpreta y ejecuta una frase escrita.
  ask "<frase>" --dry   Sólo muestra la intención (no ejecuta).
  demo [texto]       Reproduce el avatar en sus estados (para demos).
  hide               Oculta el avatar y evita que reaparezca.
  show               Vuelve a mostrar el avatar.
  quit               Apaga del todo el proceso del avatar (qs).
  status             Estado del asistente.
  version            Versión de BLOO.
  help               Esta ayuda.
"""


def _cmd_press() -> int:
    overlay.ensure_running()
    if audio.is_recording():
        util.log("Ya hay una grabación en curso; ignoro 'press'")
        return 0
    overlay.show("listening", "Te escucho…")
    if not audio.start():
        overlay.show("error", "No pude acceder al micrófono")
        return 1
    token = audio.session_token() or ""
    # Red de seguridad: si nunca llega el 'release', cortamos solos.
    util.spawn([str(BLOO_EXE), "_auto_release", token, str(config.MAX_RECORD_SECONDS)])
    return 0


def _cmd_release() -> int:
    wav = audio.stop()
    if wav is None:
        overlay.show("error", "No escuché nada")
        util.notify("BLOO", "No escuché nada. Intenta de nuevo.")
        return 1
    overlay.show("thinking", "Procesando…")
    # Procesamos en segundo plano para que soltar la tecla sea instantáneo.
    util.spawn([str(BLOO_EXE), "handle", str(wav)])
    return 0


def _cmd_auto_release(token: str, seconds: str) -> int:
    try:
        delay = float(seconds)
    except ValueError:
        delay = float(config.MAX_RECORD_SECONDS)
    time.sleep(delay)
    if audio.is_recording() and audio.session_token() == (token or None):
        util.log("Auto-release: se superó el tiempo máximo de grabación")
        return _cmd_release()
    return 0


def _cmd_handle(wav_path: str) -> int:
    return pipeline.handle(wav_path)


def _cmd_ask(args: list[str]) -> int:
    dry = "--dry" in args
    text = " ".join(a for a in args if a != "--dry").strip()
    if not text:
        print("Falta la frase. Ejemplo: bloo ask \"abre el navegador\"")
        return 1

    if dry:
        intent = nlu.interpret(text)
        print(json.dumps(dataclasses.asdict(intent), ensure_ascii=False, indent=2))
        return 0

    overlay.ensure_running()
    intent, result = pipeline.process(text)
    overlay.show("speaking" if result.ok else "error", result.message)
    mark = "✅" if result.ok else "⚠️"
    print(f"{mark} [{intent.name} · {intent.source}] {result.message}")
    return 0 if result.ok else 1


def _cmd_demo(args: list[str]) -> int:
    caption = " ".join(args) or "Hola, soy BLOO"
    overlay.ensure_running()
    was_enabled = overlay.is_enabled()
    overlay.enable()
    try:
        for state, text in (
            ("listening", "Te escucho…"),
            ("thinking", "Procesando…"),
            ("speaking", caption),
        ):
            overlay.show(state, text)
            time.sleep(2.0)
        overlay.hide()
    finally:
        # Si el avatar estaba oculto, lo dejamos como estaba.
        if not was_enabled:
            overlay.disable()
    return 0


def _cmd_hide() -> int:
    overlay.disable()
    print("Avatar oculto. No volverá a aparecer hasta que uses «bloo show»")
    print("o digas «BLOO, aparece».")
    return 0


def _cmd_show() -> int:
    overlay.ensure_running()
    overlay.enable()
    overlay.show("speaking", "¡Aquí estoy!")
    print("Avatar activado.")
    return 0


def _cmd_quit() -> int:
    if overlay.stop():
        print("Overlay detenido.")
    else:
        print("El overlay no estaba corriendo.")
    return 0


def _cmd_status() -> int:
    model_ok = config.MODEL_PATH.exists()
    print("BLOO · asistente de voz")
    print(f"  versión        : {__import__('bloo').__version__}")
    print(f"  modelo STT     : {'✓ ' if model_ok else '✗ '}{config.MODEL_PATH}")
    print(f"  grabando       : {'sí' if audio.is_recording() else 'no'}")
    print(f"  overlay        : {'activo' if overlay.is_running() else 'inactivo'}")
    print(f"  avatar         : {'visible' if overlay.is_enabled() else 'oculto (usa «bloo show»)'}")
    print(f"  Spotify socket : {'disponible' if config.SPOTIFY_SOCKET.exists() else 'no disponible'}")
    print(f"  Ollama         : {config.OLLAMA_MODEL} @ {config.OLLAMA_URL}")
    print(f"  log            : {config.LOG_FILE}")
    return 0


def main(argv: list[str]) -> int:
    util.ensure_dirs()
    if not argv:
        print(HELP)
        return 0

    command, args = argv[0], argv[1:]
    handlers = {
        "press": lambda a: _cmd_press(),
        "release": lambda a: _cmd_release(),
        "handle": lambda a: _cmd_handle(a[0]) if a else 2,
        "_auto_release": lambda a: _cmd_auto_release(a[0], a[1]) if len(a) >= 2 else 2,
        "ask": _cmd_ask,
        "demo": _cmd_demo,
        "hide": lambda a: _cmd_hide(),
        "show": lambda a: _cmd_show(),
        "quit": lambda a: _cmd_quit(),
        "status": lambda a: _cmd_status(),
        "version": lambda a: (print(__import__("bloo").__version__), 0)[1],
        "help": lambda a: (print(HELP), 0)[1],
        "-h": lambda a: (print(HELP), 0)[1],
        "--help": lambda a: (print(HELP), 0)[1],
    }

    handler = handlers.get(command)
    if handler is None:
        print(f"Comando desconocido: {command}\n")
        print(HELP)
        return 2
    return handler(args) or 0
