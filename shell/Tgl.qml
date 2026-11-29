import QtQuick

// Переключатель с подписью
Item {
    id: t
    property string label
    property bool checked: false
    signal toggled(bool v)
    width: parent ? parent.width : 300
    height: 40

    Text { anchors.verticalCenter: parent.verticalCenter; text: t.label; color: Theme.fg; font.pixelSize: 13 }
    Rectangle {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 44
        height: 24
        radius: 12
        color: t.checked ? Theme.primary : Qt.alpha(Theme.fg, 0.14)
        Behavior on color { ColorAnimation { duration: 120 } }
        Rectangle {
            y: 3
            x: t.checked ? 23 : 3
            width: 18
            height: 18
            radius: 9
            color: t.checked ? Theme.fgOnPrimary : Theme.fgDim
            Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: t.toggled(!t.checked) }
}
