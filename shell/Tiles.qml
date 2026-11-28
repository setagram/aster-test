import QtQuick
import Quickshell
import Quickshell.Widgets

// Левая половина хаба: логотип + сетка плиток из config.hub.tiles
// Плитки: "clock", "system", "app:<desktop-id>"
Item {
    id: root
    readonly property int cell: 76
    readonly property int gap: 8

    Row {
        id: head
        spacing: 10
        Flower { size: 28 }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: "aster"
            color: Theme.onSurface
            font.pixelSize: 20
            font.bold: true
        }
    }

    Flow {
        anchors.top: head.bottom
        anchors.topMargin: 18
        width: parent.width
        spacing: root.gap
        Repeater {
            model: Config.hub.tiles
            Loader {
                id: ld
                required property string modelData
                visible: item ? item.ok !== false : false
                sourceComponent: modelData === "clock" ? clockC
                               : modelData === "system" ? sysC
                               : modelData.startsWith("app:") ? appC : null
            }
        }
    }

    Component {
        id: clockC
        Rectangle {
            width: root.cell * 2 + root.gap
            height: root.cell
            radius: 20
            color: Theme.surfaceContainer
            SystemClock { id: sc; precision: SystemClock.Minutes }
            Column {
                anchors.centerIn: parent
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: Qt.formatTime(sc.date, "HH:mm"); color: Theme.primary; font.pixelSize: 26; font.bold: true }
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: Qt.formatDate(sc.date, "ddd, d MMMM"); color: Theme.onSurfaceVariant; font.pixelSize: 11 }
            }
        }
    }
    Component {
        id: sysC
        Rectangle {
            width: root.cell * 2 + root.gap
            height: root.cell
            radius: 20
            color: Theme.surfaceContainer
            Row {
                anchors.centerIn: parent
                spacing: 14
                Ring { size: 54; value: Sys.cpu; label: "CPU" }
                Ring { size: 54; value: Sys.ram; label: "RAM"; color: Theme.onSurfaceVariant }
            }
        }
    }
    Component {
        id: appC
        Item {
            id: tile
            readonly property var entry: DesktopEntries.heuristicLookup(parent.modelData.slice(4))
            readonly property bool ok: entry !== null
            visible: ok
            width: ok ? root.cell : 0
            height: root.cell
            Rectangle {
                anchors.fill: parent
                radius: 20
                color: Qt.alpha(Theme.primary, ma.pressed ? 0.16 : ma.containsMouse ? 0.1 : 0)
                Behavior on color { ColorAnimation { duration: 120 } }
                border.width: 1
                border.color: Theme.outlineVariant
            }
            IconImage {
                anchors.centerIn: parent
                implicitSize: 40
                source: tile.entry ? Quickshell.iconPath(tile.entry.icon, "application-x-executable") : ""
            }
            MouseArea {
                id: ma
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: { if (tile.entry) { State.close(); tile.entry.execute() } }
            }
        }
    }
}
