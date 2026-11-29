import QtQuick
import Quickshell

// Плавающая мини-панель: аватар (~/.face.icon), имя, lock / suspend / reboot / poweroff
Rectangle {
    id: root
    implicitHeight: 56
    radius: 28
    color: Theme.surfaceContainerHigh
    border.width: 1
    border.color: Theme.outlineVariant

    function act(cmd) { Ui.close(); Ui.run(cmd) }

    Row {
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: 8
        spacing: 10

        Avatar { size: 40 }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: Math.max(40, root.width - 40 - 16 - 20 - btns.width)
            text: Config.user
            color: Theme.fg
            font.pixelSize: 14
            font.bold: true
            elide: Text.ElideRight
        }
    }
    Row {
        id: btns
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        anchors.rightMargin: 10
        spacing: 2
        Btn { text: "Lock"; onClicked: root.act("qs -c aster ipc call lock activate") }
        Btn { text: "Sleep"; onClicked: root.act(Config.commands.suspend) }
        Btn { text: "Reboot"; armedText: "Точно?"; onClicked: root.act(Config.commands.reboot) }
        Btn { text: "Off"; armedText: "Точно?"; onClicked: root.act(Config.commands.poweroff) }
    }
}
