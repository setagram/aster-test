import QtQuick
import Quickshell
import Quickshell.Widgets

// Плавающая мини-панель: аватар (~/.face.icon), имя, lock / suspend / reboot / poweroff
Rectangle {
    id: root
    implicitHeight: 56
    radius: 28
    color: Theme.surfaceContainerHigh
    border.width: 1
    border.color: Theme.outlineVariant

    function act(cmd) { State.close(); State.run(cmd) }

    Row {
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: 8
        spacing: 10

        ClippingRectangle {
            id: av
            property int idx: 0
            readonly property var paths: [Config.home + "/.face.icon", Config.home + "/.face"]
            width: 40
            height: 40
            radius: 20
            color: Theme.primary
            Image {
                anchors.fill: parent
                visible: status === Image.Ready
                asynchronous: true
                sourceSize: Qt.size(80, 80)
                fillMode: Image.PreserveAspectCrop
                source: av.idx < av.paths.length ? "file://" + av.paths[av.idx] : ""
                onStatusChanged: if (status === Image.Error) av.idx++
            }
            Text {
                anchors.centerIn: parent
                visible: av.idx >= av.paths.length
                text: Config.user.slice(0, 1).toUpperCase()
                color: Theme.onPrimary
                font.pixelSize: 18
                font.bold: true
            }
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: Math.max(40, root.width - 40 - 16 - 20 - btns.width)
            text: Config.user
            color: Theme.onSurface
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
