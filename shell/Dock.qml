import QtQuick
import Quickshell
import Quickshell.Wayland

// Плавающий полупрозрачный док. Содержимое — config.dock.items (меняется в настройках перетаскиванием).
PanelWindow {
    id: win
    readonly property var d: Config.dock
    readonly property int pad: 6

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
                onClicked: Ui.toggle("hub")
            }
            Repeater {
                model: d.items
                Loader {
                    id: ld
                    required property string modelData
                    visible: item ? item.ok !== false : false
                    sourceComponent: modelData === "sep" ? sepC
                                   : modelData === "tray" ? trayC
                                   : modelData === "layout" ? layoutC
                                   : modelData === "clock" ? clockC
                                   : modelData.startsWith("app:") ? appC : null
                }
            }
        }
    }

    Component {
        id: sepC
        Item {
            width: 1
            height: d.size
            Rectangle { anchors.centerIn: parent; width: 1; height: parent.height * 0.5; color: Theme.outlineVariant }
        }
    }
    Component {
        id: appC
        DockApp {
            appId: parent.modelData.slice(4)
            size: d.size
        }
    }
    Component {
        id: trayC
        Tray {
            readonly property bool ok: count > 0
            window: win
            size: d.size
        }
    }
    Component {
        id: layoutC
        Text {
            readonly property bool ok: Kbd.layout !== ""
            height: d.size
            verticalAlignment: Text.AlignVCenter
            text: Kbd.layout
            color: Theme.fgDim
            font.pixelSize: 13
            font.bold: true
        }
    }
    Component {
        id: clockC
        Column {
            height: d.size
            topPadding: (d.size - implicitHeight) / 2
            leftPadding: 4
            rightPadding: 8
            Text {
                text: Qt.formatTime(clock.date, d.showSeconds ? "HH:mm:ss" : d.clockFormat)
                color: Theme.fg
                font.pixelSize: 13
                font.bold: true
            }
            Text {
                visible: d.showDate
                text: Qt.formatDate(clock.date, "dd.MM.yyyy")
                color: Theme.fgDim
                font.pixelSize: 11
            }
        }
    }
}
