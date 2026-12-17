import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Hold-to-quit for Super + Q, after Vorssaint's Delayed Quit on macOS.
// Hyprland calls start on the key press and cancel on its release. The window
// that had focus at the press closes once the hold time runs out. The binding
// passes that window's address from hyprctl: Quickshell's activeToplevel can
// lag behind focus and name the wrong window.
Item {
  id: root

  // Vorssaint's default and range (QuitProtectionSupport.swift).
  readonly property int defaultHoldMs: 800
  readonly property int minHoldMs: 250
  readonly property int maxHoldMs: 2000

  property bool holding: false
  property int holdMs: defaultHoldMs
  property string address: ""
  property string appName: ""
  property real progress: 0

  readonly property int pad: Style.space(14)
  readonly property int barWidth: Style.space(220)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function clampHold(raw) {
    var value = parseInt(String(raw), 10)
    if (!isFinite(value)) return root.defaultHoldMs
    return Math.min(root.maxHoldMs, Math.max(root.minHoldMs, value))
  }

  // Hyprland addresses are hex; anything else never reaches a dispatch.
  function normalizedAddress(raw) {
    var value = String(raw || "").trim()
    if (value !== "" && value.indexOf("0x") !== 0) value = "0x" + value
    return /^0x[0-9a-f]+$/i.test(value) ? value : ""
  }

  function toplevelFor(address) {
    var toplevels = Hyprland.toplevels ? Hyprland.toplevels.values : []
    for (var i = 0; i < toplevels.length; i++) {
      if (root.normalizedAddress(toplevels[i].address) === address) return toplevels[i]
    }
    return null
  }

  function start(rawMs, rawAddress) {
    var next = root.normalizedAddress(rawAddress)
    if (next === "") return "no-window"
    var toplevel = root.toplevelFor(next)
    var ipc = toplevel ? (toplevel.lastIpcObject || {}) : {}
    root.address = next
    // Window text is untrusted: it is shown only through PlainText sinks.
    root.appName = String(ipc["class"] || (toplevel ? toplevel.title : "") || "").substring(0, 80)
    root.holdMs = root.clampHold(rawMs)
    root.progress = 0
    root.holding = true
    // The timer decides; the bar only shows it. With animations turned off
    // Style.duration is 0, which must not make the close instant.
    quitTimer.interval = root.holdMs
    quitTimer.restart()
    fill.duration = root.holdMs
    fill.restart()
    return "ok"
  }

  function cancel() {
    if (!root.holding) return "idle"
    quitTimer.stop()
    fill.stop()
    root.holding = false
    return "ok"
  }

  function finish() {
    var target = root.address
    root.holding = false
    if (target === "") return
    // The same dispatch omarchy-hyprland-window-close-all sends.
    closer.command = ["hyprctl", "dispatch", 'hl.dsp.window.close({ window = "address:' + target + '" })']
    closer.running = true
  }

  Process { id: closer }

  Timer {
    id: quitTimer
    repeat: false
    onTriggered: root.finish()
  }

  // Linear: the bar is a clock, so it moves at a constant rate.
  NumberAnimation {
    id: fill
    target: root
    property: "progress"
    from: 0
    to: 1
    easing.type: Easing.Linear
  }

  ShellIpc {
    target: "pabu.hold-to-quit"
    function start(holdMs: string, address: string): string { return root.start(holdMs, address) }
    function cancel(): string { return root.cancel() }
    function state(): string { return root.holding ? "holding" : "idle" }
    function ping(): string { return "ok" }
  }

  TextMetrics {
    id: titleMetrics
    font.family: Style.font.family
    font.bold: true
    font.pixelSize: Style.font.title
    text: strings.t("title")
  }

  OverlayWindow {
    shown: root.holding
    shownKeyboardFocus: WlrKeyboardFocus.None
    WlrLayershell.namespace: "pabu-hold-to-quit"
    // Visual only: never take clicks from the desktop below.
    mask: Region {}

    BorderSurface {
      id: card
      width: card.borderLeft + root.pad + Math.max(root.barWidth, Math.ceil(titleMetrics.advanceWidth)) + root.pad + card.borderRight
      height: card.borderTop + root.pad + column.implicitHeight + root.pad + card.borderBottom
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.bottom: parent.bottom
      anchors.bottomMargin: Style.space(67)
      color: Util.alpha(Commons.Color.background, 0.97)
      borderSpec: Border.surfaceSpec("popups", "border", Commons.Color.popups.border, Math.max(1, Style.space(2)))
      radius: Style.cornerRadius
      // A keystroke summons it many times a day: appear and go without fading.
      opacity: root.holding ? 1 : 0

      Column {
        id: column
        anchors.fill: parent
        anchors.topMargin: card.borderTop + root.pad
        anchors.rightMargin: card.borderRight + root.pad
        anchors.bottomMargin: card.borderBottom + root.pad
        anchors.leftMargin: card.borderLeft + root.pad
        spacing: Style.space(6)

        Text {
          textFormat: Text.PlainText
          width: parent.width
          horizontalAlignment: Text.AlignHCenter
          text: strings.t("title")
          font: titleMetrics.font
          color: Commons.Color.popups.text
        }

        Text {
          textFormat: Text.PlainText
          width: parent.width
          horizontalAlignment: Text.AlignHCenter
          text: root.appName !== "" ? root.appName : strings.t("untitled")
          font.family: Style.font.family
          font.pixelSize: Style.font.body
          color: Util.alpha(Commons.Color.popups.text, 0.7)
          elide: Text.ElideRight
          maximumLineCount: 1
        }

        Item { width: 1; height: Style.space(2) }

        Rectangle {
          width: parent.width
          height: Math.max(Style.space(4), 3)
          radius: height / 2
          color: Util.alpha(Commons.Color.popups.text, 0.2)

          Rectangle {
            // Anchored so a right-to-left layout fills from the right.
            anchors.left: parent.left
            height: parent.height
            radius: parent.radius
            width: parent.width * root.progress
            color: Commons.Color.accent
          }
        }
      }
    }
  }
}
