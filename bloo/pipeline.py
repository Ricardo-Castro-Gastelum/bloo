"""Orquestación: de una grabación a una acción ejecutada.

     audio (.wav) ─► STT ─► NLU ─► acciones ─► overlay + notificación
"""
from __future__ import annotations

from . import actions, nlu, overlay, stt, util
from .actions import Result
from .nlu import Intent


def process(text: str) -> tuple[Intent, Result]:
    """Interpreta una frase ya transcrita y ejecuta su acción."""
    intent = nlu.interpret(text)
    util.log(
        f"Intención → name={intent.name} handler={intent.handler} "
        f"source={intent.source} arg={intent.arg!r}"
    )
    result = actions.dispatch(intent)
    util.log(f"Resultado → ok={result.ok} msg={result.message!r}")
    return intent, result


def _caption(intent: Intent, result: Result) -> str:
    if intent.handler == "reply":
        return result.message
    return result.message


def handle(wav_path) -> int:
    """Procesa un archivo de audio completo (se invoca en segundo plano)."""
    overlay.ensure_running()
    overlay.show("thinking", "Procesando…")

    text = stt.transcribe(wav_path)
    if not text:
        overlay.show("error", "No te escuché 🤔")
        util.notify("BLOO", "No te escuché. Intenta de nuevo.", urgency="normal")
        return 1

    intent, result = process(text)
    caption = _caption(intent, result)
    overlay.show("speaking" if result.ok else "error", caption)

    if not result.ok:
        util.notify("BLOO", f"{text}\n{result.message}", urgency="critical")
    else:
        util.notify("BLOO", caption)

    return 0 if result.ok else 1
