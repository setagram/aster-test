import QtQuick
import Quickshell
import Quickshell.Wayland

// Всплывающие уведомления над доком (макс. 3, по 6 секунд)
PanelWindow {
    id: win
    visible: Notifs.popups.length > 0
    anchors.bottom: true
    margins.bottom: Config.dock.margin + Config.dock.size + 16 + 12
    implicitWidth: 360
    implicitHeight: col.implicitHeight
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.namespace: "aster-toasts"
    WlrLayershell.layer: WlrLayer.Overlay

    Column {
        id: col
        width: parent.width
        spacing: 8
        Repeater {
            model: Notifs.popups
            NotifCard {
                required property var modelData
                n: modelData
                width: col.width
                onDismissed: Notifs.hidePopup(modelData)
                Timer {
                    interval: 6000
                    running: true
                    onTriggered: Notifs.hidePopup(parent.n)
                }
            }
        }
    }
}
