import QtQuick
import Quickshell
import Quickshell.Widgets
import Quickshell.Wayland

// Закреплённое приложение в доке. Если .desktop не найден, ячейка скрыта.
Item {
    id: root
    property string appId
    property int size: 56
    readonly property var entry: DesktopEntries.heuristicLookup(appId)
    readonly property bool running: {
        if (!entry) return false
        const id = appId.toLowerCase(), sc = (entry.startupClass || "").toLowerCase()
        return ToplevelManager.toplevels.values.some(t => {
            const a = (t.appId || "").toLowerCase()
            return a === id || (sc !== "" && a === sc)
        })
    }

    readonly property bool ok: entry !== null
    visible: ok
    width: ok ? size : 0
    height: size

    Rectangle {
        anchors.fill: parent
        radius: Config.dock.radius
        color: Qt.alpha(Theme.primary, ma.pressed ? 0.12 : ma.containsMouse ? 0.08 : 0)
        Behavior on color { ColorAnimation { duration: 120 } }
    }
    IconImage {
        anchors.centerIn: parent
        implicitSize: Math.round(root.size * 0.62)
        source: root.entry ? Quickshell.iconPath(root.entry.icon, "application-x-executable") : ""
        scale: ma.containsMouse ? 1.1 : 1
        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
    }
    Rectangle {
        visible: root.running
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 3
        width: 4
        height: 4
        radius: 2
        color: Theme.primary
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: if (root.entry) root.entry.execute()
    }
}
