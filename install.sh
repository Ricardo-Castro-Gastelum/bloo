#!/usr/bin/env bash
#
# Instalador de BLOO — asistente de voz para Omarchy / Hyprland.
#
# Es idempotente: podés ejecutarlo varias veces sin romper nada.
#
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_LINK="$HOME/.config/omarchy/bloo"
MODELS_DIR="$HOME/.local/share/bloo/models"
MODEL="$MODELS_DIR/ggml-base.bin"
FALLBACK_MODEL="$HOME/.config/omarchy/voice-assistant/models/ggml-base.bin"
BINDINGS="$HOME/.config/hypr/bindings.lua"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin"

info() { printf '\033[1;36m::\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m✓\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m✗\033[0m %s\n' "$*" >&2; exit 1; }

info "Instalando BLOO desde $REPO_DIR"

# --- 1. Dependencias externas ----------------------------------------------
missing=()
for bin in whisper-cli pw-record qs hyprctl; do
  command -v "$bin" >/dev/null 2>&1 || missing+=("$bin")
done
if ((${#missing[@]})); then
  warn "Faltan binarios: ${missing[*]}"
  warn "En Omarchy: whisper.cpp y quickshell ya vienen instalados; revisá tu PATH."
fi

# --- 2. Permisos y directorios ---------------------------------------------
chmod +x "$REPO_DIR/bin/bloo"
mkdir -p "$MODELS_DIR" "$HOME/.local/state/bloo" "$HOME/.cache/bloo"
ok "Directorios de datos, estado y caché listos"

# --- 3. Modelo de reconocimiento de voz ------------------------------------
if [[ -f "$MODEL" ]]; then
  ok "Modelo ya presente: $MODEL"
elif [[ -f "$FALLBACK_MODEL" ]]; then
  ln -sf "$FALLBACK_MODEL" "$MODEL"
  ok "Enlacé el modelo existente del prototipo -> $MODEL"
else
  warn "No encontré el modelo ggml-base.bin."
  echo "   Descargalo con:"
  echo "     curl -L -o \"$MODEL\" \"$MODEL_URL\""
fi

# --- 4. Enlace de configuración --------------------------------------------
mkdir -p "$HOME/.config/omarchy"
ln -sfn "$REPO_DIR" "$CONFIG_LINK"
ok "Enlace: $CONFIG_LINK -> $REPO_DIR"

# --- 4b. Comando `bloo` en el PATH -----------------------------------------
mkdir -p "$HOME/.local/bin"
ln -sfn "$REPO_DIR/bin/bloo" "$HOME/.local/bin/bloo"
ok "Comando: $HOME/.local/bin/bloo -> $REPO_DIR/bin/bloo"
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) warn "Añadí ~/.local/bin a tu PATH para usar «bloo» en cualquier terminal" ;;
esac

# --- 5. Plugin de Spotify (Omarchy Spotify) --------------------------------
if command -v omarchy >/dev/null 2>&1 && command -v jq >/dev/null 2>&1; then
  plugin_json="$(omarchy plugin list --json 2>/dev/null || echo '[]')"
  if echo "$plugin_json" | jq -e '.[] | select(.id == "quickshell.spotify")' >/dev/null 2>&1; then
    if [[ "$(echo "$plugin_json" | jq -r '.[] | select(.id == "quickshell.spotify") | .enabled')" == "true" ]]; then
      ok "Plugin quickshell.spotify ya habilitado"
    else
      if omarchy plugin enable quickshell.spotify >/dev/null 2>&1; then
        ok "Plugin quickshell.spotify habilitado"
      else
        warn "No pude habilitar quickshell.spotify; hacelo con: omarchy plugin enable quickshell.spotify"
      fi
    fi
  fi
else
  warn "Omito la configuración de Spotify (falta 'omarchy' o 'jq')"
fi

# --- 6. Atajo de teclado en Hyprland ---------------------------------------
BIND_LINES=$(cat <<'EOF'

-- BLOO - Asistente de voz (mantener para hablar, soltar para enviar)
o.bind("SUPER + SHIFT + V", "BLOO: hablar", "~/.config/omarchy/bloo/bin/bloo press")
o.bind("SUPER + SHIFT + V", "BLOO: enviar comando", "~/.config/omarchy/bloo/bin/bloo release", { release = true })
EOF
)

if [[ -f "$BINDINGS" ]]; then
  if grep -q "omarchy/bloo/bin/bloo" "$BINDINGS"; then
    ok "Atajo ya presente en $BINDINGS"
  else
    cp "$BINDINGS" "$BINDINGS.bak.$(date +%s)"
    # Desactiva el atajo viejo del prototipo si existiera.
    sed -i '/voice-assistant\/toggle\.sh/ s/^/-- desactivado por BLOO: /' "$BINDINGS"
    printf '%s\n' "$BIND_LINES" >> "$BINDINGS"
    ok "Atajo añadido a $BINDINGS (recargá Hyprland para aplicarlo)"
  fi
else
  warn "No encontré $BINDINGS. Añadí manualmente:"
  printf '%s\n' "$BIND_LINES"
fi

# --- 7. Resumen -------------------------------------------------------------
echo
info "Estado de BLOO:"
"$REPO_DIR/bin/bloo" status || true
echo
ok "Instalación completa."
echo "   • Probá sin micrófono:   bloo ask \"abre el navegador\" --dry"
echo "   • Demostración visual:   bloo demo"
echo "   • Recargá Hyprland:      hyprctl reload   (o SUPER + SHIFT + R)"
echo "   • Usá el asistente:      mantené SUPER + SHIFT + V y hablá"
