// Overlay de BLOO — avatar minimalista (un círculo con dos ojos ovalados).
//
// Superficie de capa (layer-shell) a pantalla completa, transparente y
// "clicable a través" (mask vacía). El estado se lee de un archivo JSON que
// vigila Python vía FileView:
//
//   ~/.cache/bloo/overlay.json → {"visible": true, "state": "...", "caption": "..."}
//
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

PanelWindow {
  id: root

  property bool opened: false
  property string mode: "idle"       // idle | listening | thinking | speaking | error
  property string caption: ""

  visible: root.opened
  anchors { top: true; bottom: true; left: true; right: true }
  color: "transparent"
  WlrLayershell.namespace: "bloo"
  WlrLayershell.layer: WlrLayer.Overlay
  WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
  exclusionMode: ExclusionMode.Ignore
  // Superficie sólo visual: región de entrada vacía, no bloquea clics.
  mask: Region {}

  FileView {
    id: stateFile
    path: Quickshell.env("HOME") + "/.cache/bloo/overlay.json"
    watchChanges: true
    blockLoading: true
    onTextChanged: root.apply()
    onFileChanged: root.apply()
  }

  // Respaldo: releemos el archivo periódicamente por si watchChanges no
  // dispara en esta versión de Quickshell (es un archivo diminuto).
  Timer {
    interval: 150
    running: true
    repeat: true
    onTriggered: {
      stateFile.reload()
      root.apply()
    }
  }

  function apply() {
    try {
      var p = JSON.parse(stateFile.text() || "{}")
      root.mode = p.state || "idle"
      root.caption = p.caption || ""
      root.opened = p.visible === true
      if (root.opened && (root.mode === "speaking" || root.mode === "error"))
        hideTimer.restart()
      else if (root.mode === "listening" || root.mode === "thinking")
        hideTimer.stop()
    } catch (e) {
      // Archivo a medio escribir o JSON inválido: ignoramos este cambio.
    }
  }

  Timer {
    id: hideTimer
    interval: 3200
    onTriggered: root.opened = false
  }

  IpcHandler {
    target: "bloo"
    function ping(): string {
      return "ok"
    }
    function hide(): string {
      root.opened = false
      return "ok"
    }
    function state(): string {
      return root.mode
    }
  }

  Bloo {
    id: avatar
    mode: root.mode
    caption: root.caption
    anchors.horizontalCenter: parent.horizontalCenter
    anchors.verticalCenter: parent.verticalCenter
    opacity: root.opened ? 1 : 0

    Behavior on opacity {
      NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
    }
  }
}
