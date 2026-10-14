// Avatar de BLOO: un círculo oscuro con dos ojos ovalados verticales.
// El estado ("mode") cambia el color, el brillo y la animación.
import QtQuick

Item {
  id: root

  property string mode: "idle"
  property string caption: ""

  readonly property bool listening: mode === "listening"
  readonly property bool thinking: mode === "thinking"
  readonly property bool speaking: mode === "speaking"
  readonly property bool failed: mode === "error"

  readonly property color accent: failed ? "#ff6b6b" : "#8be9fd"
  readonly property color bodyColor: "#0b1620"
  readonly property color eyeColor: failed ? "#ffd0d0" : "#eafcff"

  // 1 = ojo abierto, ~0 = parpadeando.
  property real lid: 1.0
  Behavior on lid { NumberAnimation { duration: 90 } }

  // Pulso de los ojos al hablar.
  property real jaw: 1.0

  // Desplazamiento vertical de los ojos (mirando arriba al pensar).
  property real gaze: 0
  Behavior on gaze { NumberAnimation { duration: 220; easing.type: Easing.InOutQuad } }

  onThinkingChanged: gaze = thinking ? -7 : 0

  implicitWidth: Math.max(240, captionText.width + 40)
  implicitHeight: 196 + (caption.length > 0 ? captionText.implicitHeight + 30 : 0)

  // --- Parpadeo -------------------------------------------------------------
  Timer {
    interval: 3400
    running: true
    repeat: true
    triggeredOnStart: false
    onTriggered: blinkAnim.restart()
  }
  SequentialAnimation {
    id: blinkAnim
    NumberAnimation { target: root; property: "lid"; to: 0.12; duration: 90 }
    NumberAnimation { target: root; property: "lid"; to: 1.0; duration: 120 }
  }

  // --- Pulso al hablar ------------------------------------------------------
  SequentialAnimation on jaw {
    running: root.speaking
    loops: Animation.Infinite
    NumberAnimation { to: 0.7; duration: 220; easing.type: Easing.InOutQuad }
    NumberAnimation { to: 1.0; duration: 220; easing.type: Easing.InOutQuad }
  }

  // --- Halo tipo sonar (escuchando) ----------------------------------------
  Rectangle {
    id: halo
    visible: root.listening
    anchors.horizontalCenter: face.horizontalCenter
    anchors.verticalCenter: face.verticalCenter
    width: 168
    height: 168
    radius: width / 2
    color: "transparent"
    border.width: 2
    border.color: root.accent
    opacity: 0
    scale: 1

    SequentialAnimation on scale {
      running: root.listening
      loops: Animation.Infinite
      NumberAnimation { from: 1.0; to: 1.5; duration: 1100; easing.type: Easing.OutCubic }
      NumberAnimation { from: 1.5; to: 1.0; duration: 0 }
    }
    SequentialAnimation on opacity {
      running: root.listening
      loops: Animation.Infinite
      NumberAnimation { from: 0.65; to: 0.0; duration: 1100; easing.type: Easing.OutCubic }
      NumberAnimation { from: 0.0; to: 0.65; duration: 0 }
    }
  }

  // --- Cara -----------------------------------------------------------------
  Item {
    id: face
    width: 168
    height: 168
    anchors.horizontalCenter: parent.horizontalCenter
    y: 14

    // Resplandor suave detrás del cuerpo.
    Rectangle {
      anchors.fill: parent
      radius: width / 2
      color: root.accent
      opacity: root.listening ? 0.24 : (root.speaking ? 0.20 : (root.thinking ? 0.16 : 0.10))
      Behavior on opacity { NumberAnimation { duration: 220 } }
    }

    // Cuerpo (círculo).
    Rectangle {
      id: body
      anchors.centerIn: parent
      width: 150
      height: 150
      radius: width / 2
      color: root.bodyColor
      border.width: 3
      border.color: root.accent
      Behavior on border.color { ColorAnimation { duration: 220 } }

      SequentialAnimation on scale {
        running: root.speaking
        loops: Animation.Infinite
        NumberAnimation { to: 1.05; duration: 260; easing.type: Easing.InOutQuad }
        NumberAnimation { to: 0.98; duration: 260; easing.type: Easing.InOutQuad }
      }

      // Ojos: dos óvalos verticales.
      Item {
        id: eyesWrap
        width: 22 * 2 + 26
        height: 44
        x: (parent.width - width) / 2
        y: (parent.height - height) / 2 + root.gaze
        Behavior on y { NumberAnimation { duration: 220; easing.type: Easing.InOutQuad } }

        readonly property real eyeHeight: 44 * root.lid * (root.speaking ? root.jaw : 1.0)

        Rectangle {
          x: 0
          y: (parent.height - height) / 2
          width: 22
          height: eyesWrap.eyeHeight
          radius: width / 2
          color: root.eyeColor
        }
        Rectangle {
          x: 22 + 26
          y: (parent.height - height) / 2
          width: 22
          height: eyesWrap.eyeHeight
          radius: width / 2
          color: root.eyeColor
        }
      }
    }
  }

  // --- Leyenda / respuesta --------------------------------------------------
  Rectangle {
    id: captionBox
    visible: root.caption.length > 0
    anchors.top: face.bottom
    anchors.topMargin: 16
    anchors.horizontalCenter: parent.horizontalCenter
    width: captionText.width + 36
    height: captionText.implicitHeight + 20
    radius: 14
    color: "#141f2b"
    border.width: 1
    border.color: root.accent
    opacity: visible ? 0.95 : 0
  }

  Text {
    id: captionText
    anchors.centerIn: captionBox
    width: Math.min(implicitWidth, 640)
    horizontalAlignment: Text.AlignHCenter
    wrapMode: Text.WordWrap
    text: root.caption
    color: "#eafcff"
    font.pixelSize: 17
    font.bold: true
  }
}
