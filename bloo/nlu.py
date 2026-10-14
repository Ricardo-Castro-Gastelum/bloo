"""Interpretación de lenguaje natural (NLU).

Estrategia híbrida, típica de un sistema inteligente:

  1. Capa simbólica (reglas): patrones regex cargados de `data/intents.json`.
     Es rápida, determinista y explicable — cubre los comandos frecuentes.
  2. Capa de respaldo (LLM local): si ninguna regla coincide, se consulta un
     modelo de lenguaje (Ollama) que traduce la frase libre a una acción
     estructurada.

Primero normalizamos el texto (minúsculas, sin acentos ni signos) y quitamos
la palabra de activación ("BLOO").
"""
from __future__ import annotations

import json
import re
import unicodedata
import urllib.request
from dataclasses import dataclass, field

from . import config, util


@dataclass
class Intent:
    """Resultado de interpretar una frase."""

    name: str
    handler: str
    arg: str = ""
    source: str = "none"          # rule | llm | none
    text: str = ""                # transcripción original
    extra: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.handler not in ("", "reply", "unknown")


# --- Normalización ---------------------------------------------------------

_WAKE = re.compile(
    r"^(?:(?:hey|hola|oye|ok|okay|ey)\s+)?(?:bloo|blue|bloh|blu|blo)\b[\s,.]*"
)
_FILLER = re.compile(r"\b(?:por favor|please)\b")

_NUMBER_WORDS = {
    "un": 1, "uno": 1, "una": 1, "primero": 1,
    "dos": 2, "segundo": 2,
    "tres": 3, "tercero": 3,
    "cuatro": 4, "cuarto": 4,
    "cinco": 5, "quinto": 5,
    "seis": 6, "sexto": 6,
    "siete": 7, "septimo": 7,
    "ocho": 8, "octavo": 8,
    "nueve": 9, "noveno": 9,
    "diez": 10, "decimo": 10,
}


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


# Correcciones de confusiones frecuentes del reconocimiento de voz (STT).
# Se aplican palabra por palabra tras normalizar.
_STT_CORRECTIONS = {
    "sierra": "cierra",
    "ciera": "cierra",
    "habre": "abre",
    "bolumen": "volumen",
    "columen": "volumen",
    "volumn": "volumen",
    "espotify": "spotify",
    "spoty": "spotify",
    "spoti": "spotify",
    "yutub": "youtube",
    "yutube": "youtube",
    "gugol": "google",
    "gugle": "google",
    "crome": "chrome",
    "cromium": "chromium",
    "chromiun": "chromium",
    "nautilos": "nautilus",
    "cansion": "cancion",
    "reproduse": "reproduce",
    "bentana": "ventana",
    "siguente": "siguiente",
}


def normalize(text: str) -> str:
    """Minúsculas, sin acentos ni signos, espacios colapsados."""
    text = strip_accents(text.lower())
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    words = [_STT_CORRECTIONS.get(word, word) for word in text.split()]
    return " ".join(words)


def strip_wakeword(normalized: str) -> tuple[str, bool]:
    """Quita 'BLOO' (y saludos) del inicio. Devuelve (texto, hubo_wakeword)."""
    text = normalized
    for _ in range(3):
        new = _WAKE.sub("", text).strip()
        if new == text:
            break
        text = new
    return text, text != normalized


def es_number(token: str) -> int | None:
    """Convierte '3' o 'tres' en el entero 3."""
    token = normalize(token)
    if token.isdigit():
        return int(token)
    return _NUMBER_WORDS.get(token)


# --- Capa de reglas --------------------------------------------------------

def _load_rules():
    try:
        data = json.loads(config.INTENTS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        util.log(f"No pude cargar intenciones: {exc}", "ERROR")
        return []

    compiled = []
    for intent in data.get("intents", []):
        for pattern in intent.get("patterns", []):
            try:
                compiled.append((re.compile(pattern), intent["name"], intent["handler"]))
            except re.error as exc:
                util.log(f"Patrón inválido {pattern!r}: {exc}", "WARN")
    return compiled


_RULES = _load_rules()


def classify_rules(normalized: str) -> Intent | None:
    """Devuelve la primera intención cuyas reglas hagan match, o None."""
    query = _FILLER.sub("", normalized).strip()
    if not query:
        return None
    for regex, name, handler in _RULES:
        match = regex.fullmatch(query)
        if match:
            arg = match.group(match.lastindex) if match.lastindex else ""
            return Intent(name=name, handler=handler, arg=(arg or "").strip(), source="rule")
    return None


# --- Capa de LLM local -----------------------------------------------------

_ACTION_TO_HANDLER = {
    "launch": "app",
    "run": "run",
    "url": "url",
    "reply": "reply",
    "spotify": "spotify_cmd",
    "media": "media",
    "close": "close_window",
    "close_all": "close_all",
    "workspace": "workspace",
}

_SYSTEM_PROMPT = """\
Eres BLOO, un asistente de voz que controla un escritorio Linux con Hyprland \
(usando comandos de Omarchy). El usuario habla en español y espera que ejecutes \
acciones en su sistema.

Responde SOLO con un JSON válido (comillas dobles, sin markdown, sin texto extra):
{{"action": "<accion>", "command": "<valor>", "description": "<español>"}}

Acciones disponibles:
- "launch": abrir una app por su nombre de comando exacto \
(chromium, code, alacritty, nautilus, libreoffice, mpv, kitty, foot).
- "run": ejecutar un comando de shell (control del sistema). Para cerrar la \
ventana activa usa exactamente: hyprctl dispatch 'hl.dsp.window.close()'.
- "url": abrir una URL completa (https://...).
- "spotify": controlar Spotify. command ∈ \
play | pause | next | previous | stop.
- "media": controlar cualquier reproductor activo con playerctl. command ∈ \
play-pause | next | previous.
- "reply": responder una pregunta o cuando no haya nada que ejecutar.

Ejemplos:
- "abre chromium" -> {{"action": "launch", "command": "chromium", "description": "Abriendo Chromium"}}
- "abre una terminal" -> {{"action": "launch", "command": "alacritty", "description": "Abriendo la terminal"}}
- "cierra la ventana" -> {{"action": "run", "command": "hyprctl dispatch 'hl.dsp.window.close()'", "description": "Cerrando la ventana"}}
- "reproduce musica" -> {{"action": "spotify", "command": "play", "description": "Reproduciendo música en Spotify"}}
- "pausa la musica" -> {{"action": "spotify", "command": "pause", "description": "Pausando la música"}}
- "ve al escritorio 3" -> {{"action": "run", "command": "hyprctl dispatch 'hl.dsp.focus({{ workspace = 3 }})'", "description": "Cambiando al escritorio 3"}}
- "abre youtube" -> {{"action": "url", "command": "https://www.youtube.com", "description": "Abriendo YouTube"}}

Frase del usuario: "{phrase}"
Responde con el JSON (solo el JSON):"""


def _extract_json(raw: str):
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return None
    candidate = match.group(0)
    for attempt in (candidate, re.sub(r"'", '"', candidate)):
        try:
            return json.loads(attempt)
        except json.JSONDecodeError:
            continue
    return None


def llm_classify(text: str) -> Intent | None:
    """Traduce una frase libre a una acción usando el modelo local (Ollama)."""
    payload = json.dumps({
        "model": config.OLLAMA_MODEL,
        "prompt": _SYSTEM_PROMPT.format(phrase=text),
        "stream": False,
        "temperature": 0.1,
    }).encode()

    request = urllib.request.Request(
        config.OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=config.OLLAMA_TIMEOUT) as response:
            data = json.loads(response.read().decode())
    except Exception as exc:  # noqa: BLE001 - cualquier fallo del LLM es no fatal
        util.log(f"LLM no disponible: {exc}", "WARN")
        return None

    parsed = _extract_json(data.get("response", ""))
    if not parsed:
        util.log(f"Respuesta del LLM no parseable: {data.get('response','')!r}", "WARN")
        return None

    action = str(parsed.get("action", "reply")).lower()
    handler = _ACTION_TO_HANDLER.get(action, "reply")
    command = str(parsed.get("command", "")).strip()
    description = str(parsed.get("description", "")).strip()

    # Si el LLM sólo quiere responder (reply) sin comando, mostramos su
    # explicación en español en lugar de un mensaje vacío.
    if handler == "reply" and not command:
        command = description or "No entendí ese comando."

    intent = Intent(name=f"llm_{action}", handler=handler, arg=command, source="llm", text=text)
    intent.extra["description"] = description
    return intent


# --- API pública -----------------------------------------------------------

def interpret(text: str) -> Intent:
    """Interpreta una frase completa: reglas primero, LLM como respaldo."""
    normalized = normalize(text)
    query, _had_wake = strip_wakeword(normalized)

    rule_intent = classify_rules(query)
    if rule_intent:
        rule_intent.text = text
        return rule_intent

    llm_intent = llm_classify(text)
    if llm_intent:
        return llm_intent

    return Intent(
        name="unknown",
        handler="reply",
        arg="No entendí ese comando.",
        source="none",
        text=text,
    )
