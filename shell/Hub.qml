import QtQuick
import Quickshell
import Quickshell.Wayland

// Оверлей: хаб (виджеты + уведомления) или лаунчер. Живёт только пока открыт (LazyLoader в shell.qml).
PanelWindow {
    id: win
    anchors { top: true; bottom: true; left: true; right: true }
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "aster-hub"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

    // клик мимо панели закрывает
    MouseArea {
        anchors.fill: parent
        onClicked: State.close()
    }

    Rectangle {
        id: panel
        readonly property int dockSpace: Config.dock.size + Config.dock.margin + 16 + 12
        width: Math.min(820, win.width - 32)
        height: Math.min(500, win.height - dockSpace - 32)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: dockSpace
        radius: 28
        color: Qt.alpha(Theme.surface, Config.hub.opacity)
        border.width: 1
        border.color: Theme.outlineVariant

        opacity: 0
        transform: Translate { id: tr; y: 10; Behavior on y { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } } }
        Component.onCompleted: { opacity = 1; tr.y = 0 }
        Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }

        // поглощает клики внутри панели
        MouseArea { anchors.fill: parent }

        Loader {
            anchors.fill: parent
            sourceComponent: State.mode === "launcher" ? launcherC : hubC
        }
    }

    Component {
        id: hubC
        Item {
            focus: true
            Component.onCompleted: forceActiveFocus()
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape) { State.close(); event.accepted = true }
                else if (event.text.length > 0 && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier))) {
                    // начали печатать: превращаемся в лаунчер
                    State.pendingText = event.text
                    State.mode = "launcher"
                    event.accepted = true
                }
            }
            Row {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 16
                Tiles { width: 344; height: parent.height }
                HubRight { width: parent.width - 344 - 16; height: parent.height }
            }
        }
    }
    Component {
        id: launcherC
        Launcher { }
    }
}
