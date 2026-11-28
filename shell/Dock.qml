import QtQuick
import Quickshell
import Quickshell.Wayland

// Плавающий полупрозрачный док. Всё берётся из config.json (Config.dock).
PanelWindow {
    id: win
    readonly property var d: Config.dock
    readonly property int pad: 8

    anchors.bottom: true
    margins.bottom: d.margin
    implicitWidth: bar.implicitWidth
    implicitHeight: bar.implicitHeight
    exclusiveZone: d.reserveSpace ? implicitHeight : 0
    color: "transparent"
    WlrLayershell.namespace: "aster-dock"

    SystemClock {
        id: clock
        precision: d.showSeconds ? SystemClock.Seconds : SystemClock.Minutes
    }

    Rectangle {
        id: bar
        implicitWidth: row.implicitWidth + win.pad * 2
        implicitHeight: d.size + win.pad * 2
        radius: d.radius + win.pad
        color: Qt.alpha(Theme.surfaceContainer, d.opacity)
        border.width: 1
        border.color: Qt.alpha(Theme.outlineVariant, d.borderOpacity)

        Row {
            id: row
            anchors.centerIn: parent
            spacing: d.spacing

            ExploreButton {
                size: d.size
                onClicked: State.toggle("hub")
            }
            Item {
                width: 1
                height: d.size
                Rectangle { anchors.centerIn: parent; width: 1; height: parent.height * 0.5; color: Theme.outlineVariant }
            }
            Repeater {
                model: d.pinned
                DockApp {
                    required property string modelData
                    appId: modelData
                    size: d.size
                }
            }
            Tray {
                visible: d.showTray && count > 0
                window: win
                size: d.size
            }
            Text {
                visible: d.showLayout && Kbd.layout !== ""
                height: d.size
                verticalAlignment: Text.AlignVCenter
                text: Kbd.layout
                color: Theme.onSurfaceVariant
                font.pixelSize: 13
                font.bold: true
            }
            Column {
                visible: d.showClock
                height: d.size
                topPadding: (d.size - implicitHeight) / 2
                leftPadding: 4
                rightPadding: 8
                Text {
                    text: Qt.formatTime(clock.date, d.showSeconds ? "HH:mm:ss" : d.clockFormat)
                    color: Theme.onSurface
                    font.pixelSize: 14
                    font.bold: true
                }
                Text {
                    visible: d.showDate
                    text: Qt.formatDate(clock.date, "dd.MM.yyyy")
                    color: Theme.onSurfaceVariant
                    font.pixelSize: 11
                }
            }
        }
    }
}
