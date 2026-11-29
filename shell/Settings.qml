import QtQuick
import Quickshell

// Окно настроек. Открывается: кнопка ⚙ в хабе или  qs -c aster ipc call aster settings
FloatingWindow {
    id: win
    title: "Aster — настройки"
    color: Theme.surface
    implicitWidth: 900
    implicitHeight: 640
    minimumSize: Qt.size(900, 640)
    maximumSize: Qt.size(900, 640)
    onVisibleChanged: if (!visible) Ui.settingsOpen = false

    property int page: 0
    readonly property var pages: ["Внешний вид", "Виджеты", "Тема", "Команды"]

    Rectangle {
        id: side
        width: 210
        height: parent.height
        color: Qt.alpha(Theme.surfaceContainer, 0.7)

        Row {
            x: 18
            y: 18
            spacing: 10
            Flower { size: 26 }
            Text { anchors.verticalCenter: parent.verticalCenter; text: "Настройки"; color: Theme.fg; font.pixelSize: 16; font.bold: true }
        }
        Column {
            x: 12
            y: 72
            width: parent.width - 24
            spacing: 4
            Repeater {
                model: win.pages
                Rectangle {
                    required property string modelData
                    required property int index
                    width: parent.width
                    height: 40
                    radius: 20
                    color: win.page === index ? Qt.alpha(Theme.primary, 0.18) : nm.containsMouse ? Qt.alpha(Theme.primary, 0.08) : "transparent"
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        x: 16
                        text: modelData
                        color: win.page === index ? Theme.primary : Theme.fgDim
                        font.pixelSize: 13
                        font.bold: win.page === index
                    }
                    MouseArea { id: nm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.page = index }
                }
            }
        }
        Text {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 14
            x: 18
            text: "~/.config/aster/config.json"
            color: Theme.fgDim
            font.pixelSize: 10
        }
    }

    Loader {
        anchors { left: side.right; top: parent.top; bottom: parent.bottom; right: parent.right }
        sourceComponent: [lookC, widgetsC, themeC, cmdC][win.page]
    }
    Component { id: lookC; PageLook { } }
    Component { id: widgetsC; PageWidgets { } }
    Component { id: themeC; PageTheme { } }
    Component { id: cmdC; PageCommands { } }
}
