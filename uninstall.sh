#!/usr/bin/env bash
#
# Desinstalador de BLOO. Quita el enlace de configuración y el atajo de
# Hyprland. No borra tus datos (log, modelos) por si querés conservarlos.
#
set -euo pipefail

CONFIG_LINK="$HOME/.config/omarchy/bloo"
BINDINGS="$HOME/.config/hypr/bindings.lua"

ok()   { printf '\033[1;32m✓\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!\033[0m %s\n' "$*"; }

if [[ -L "$CONFIG_LINK" ]]; then
  rm -f "$CONFIG_LINK"
  ok "Enlace eliminado: $CONFIG_LINK"
fi

if [[ -L "$HOME/.local/bin/bloo" ]]; then
  rm -f "$HOME/.local/bin/bloo"
  ok "Comando eliminado: $HOME/.local/bin/bloo"
fi

if [[ -f "$BINDINGS" ]] && grep -q "omarchy/bloo/bin/bloo" "$BINDINGS"; then
  cp "$BINDINGS" "$BINDINGS.bak.$(date +%s)"
  # Comenta las líneas del atajo de BLOO.
  sed -i '/omarchy\/bloo\/bin\/bloo/ s/^/-- /' "$BINDINGS"
  sed -i '/-- BLOO - Asistente de voz/ { n; s/^o\.bind/-- o.bind/ }' "$BINDINGS" || true
  ok "Atajo comentado en $BINDINGS (recargá Hyprland)"
fi

# Detiene el overlay si está corriendo.
pkill -f "[P]rojects/bloo/shell" 2>/dev/null && ok "Overlay detenido" || true

warn "Tus datos siguen en ~/.local/state/bloo y ~/.local/share/bloo"
echo "Para borrarlos del todo:  rm -rf ~/.local/state/bloo ~/.local/share/bloo ~/.cache/bloo"
