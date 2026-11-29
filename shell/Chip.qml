import QtQuick
import Quickshell
import Quickshell.Widgets

// Перетаскиваемая плашка виджета/приложения. token: app:<id> | clock | layout | tray | sep | system
Rectangle {
    id: chip
    property string token
    property string origin: "palette"   // dock | hub | palette
    property int idx: -1
    property Item overlay               // слой поверх всего, куда плашка переезжает при перетаскивании
    property bool removable: true
    signal removeClicked()

    readonly property bool isApp: token.startsWith("app:")
    readonly property var entry: isApp ? DesktopEntries.heuristicLookup(token.slice(4)) : null
    readonly property string title: isApp ? (entry ? entry.name : token.slice(4))
        : token === "clock" ? "Часы" : token === "layout" ? "Раскладка" : token === "tray" ? "Трей"
        : token === "sep" ? "Разделитель" : token === "system" ? "CPU / RAM" : token

    implicitWidth: row.implicitWidth + 20 + (removable ? 24 : 0)
    implicitHeight: 38
    radius: 12
    color: ma.containsMouse || ma.drag.active ? Theme.surfaceContainerHigh : Theme.surfaceContainer
    border.width: 1
    border.color: ma.drag.active ? Theme.primary : Theme.outlineVariant
    opacity: ma.drag.active ? 0.9 : 1

    Drag.active: ma.drag.active
    Drag.keys: ["aster-chip"]
    Drag.hotSpot.x: width / 2
    Drag.hotSpot.y: height / 2

    states: State {
        when: ma.drag.active
        ParentChange { target: chip; parent: chip.overlay }
        PropertyChanges { target: chip; z: 1000 }
    }

    Row {
        id: row
        anchors.verticalCenter: parent.verticalCenter
        x: 10
        spacing: 8
        IconImage {
            visible: chip.isApp
            implicitSize: 20
            anchors.verticalCenter: parent.verticalCenter
            source: chip.entry ? Quickshell.iconPath(chip.entry.icon, "application-x-executable") : ""
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: chip.title
            color: chip.entry === null && chip.isApp ? Theme.fgDim : Theme.fg
            font.pixelSize: 12
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        anchors.rightMargin: chip.removable ? 24 : 0
        hoverEnabled: true
        cursorShape: drag.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        drag.target: chip
        drag.threshold: 6
    }

    Text {
        visible: chip.removable
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        text: "×"
        color: xm.containsMouse ? Theme.error : Theme.fgDim
        font.pixelSize: 16
        MouseArea {
            id: xm
            anchors.fill: parent
            anchors.margins: -4
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: chip.removeClicked()
        }
    }
}
