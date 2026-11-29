import QtQuick
import Quickshell
import Quickshell.Widgets
import Quickshell.Hyprland
import Quickshell.Services.SystemTray

// Трей: кнопка «^» в доке, иконки во всплывающем окошке
Item {
    id: root
    property var window     // PanelWindow дока
    property int size: 56
    property bool open: false
    readonly property int count: SystemTray.items.values.length

    visible: count > 0
    width: visible ? Math.round(size * 0.5) : 0
    height: size

    Rectangle {
        anchors.fill: parent
        radius: Config.dock.radius
        color: Qt.alpha(Theme.primary, root.open ? 0.12 : ma.containsMouse ? 0.08 : 0)
    }
    Text {
        anchors.centerIn: parent
        text: "^"
        rotation: root.open ? 180 : 0
        color: Theme.fgDim
        font.pixelSize: 16
        font.bold: true
        Behavior on rotation { NumberAnimation { duration: 180 } }
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.open = !root.open
    }

    PopupWindow {
        id: pop
        visible: root.open
        anchor.window: root.window
        anchor.item: root
        anchor.edges: Edges.Top
        anchor.gravity: Edges.Top
        implicitWidth: grid.implicitWidth + 16
        implicitHeight: grid.implicitHeight + 16 + 8
        color: "transparent"

        HyprlandFocusGrab {
            windows: [pop]
            active: root.open
            onCleared: root.open = false
        }

        Rectangle {
            anchors.fill: parent
            anchors.bottomMargin: 8
            radius: 14
            color: Qt.alpha(Theme.surfaceContainer, 0.95)
            border.width: 1
            border.color: Theme.outlineVariant

            Grid {
                id: grid
                anchors.centerIn: parent
                columns: 6
                spacing: 4
                Repeater {
                    model: SystemTray.items
                    Item {
                        id: cell
                        required property var modelData
                        width: 28
                        height: 28
                        Rectangle {
                            anchors.fill: parent
                            radius: 9
                            color: Qt.alpha(Theme.primary, cma.containsMouse ? 0.1 : 0)
                        }
                        IconImage {
                            anchors.centerIn: parent
                            implicitSize: 16
                            source: cell.modelData.icon
                        }
                        MouseArea {
                            id: cma
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                            onClicked: mouse => {
                                if (mouse.button === Qt.LeftButton) cell.modelData.activate()
                                else if (mouse.button === Qt.MiddleButton) cell.modelData.secondaryActivate()
                                else if (cell.modelData.hasMenu) {
                                    const p = cell.mapToItem(pop.contentItem, mouse.x, mouse.y)
                                    cell.modelData.display(pop, p.x, p.y)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
