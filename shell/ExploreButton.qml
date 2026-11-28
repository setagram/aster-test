import QtQuick

// Кнопка действия в доке. Цвета только из токенов темы.
Rectangle {
    id: b
    property int size: 56
    signal clicked()

    width: size
    height: size
    radius: Config.dock.radius
    color: Theme.surfaceContainerHigh
    border.width: 1
    border.color: ma.pressed ? Qt.alpha(Theme.primary, 0.6) : ma.containsMouse ? Qt.alpha(Theme.primary, 0.4) : Theme.outlineVariant
    scale: ma.pressed ? 0.96 : 1
    Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
    Behavior on border.color { ColorAnimation { duration: 180 } }

    // state layer
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: Theme.primary
        opacity: ma.pressed ? 0.12 : ma.containsMouse ? 0.08 : 0
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }
    Flower {
        anchors.centerIn: parent
        size: Math.round(b.size * 0.46)
        scale: ma.containsMouse ? 1.06 : 1
        Behavior on scale { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: b.clicked()
    }
}
