import QtQuick

// Текстовая кнопка со state layer (MD3: hover 8%, pressed 12%)
Rectangle {
    id: b
    property string text
    property string armedText: ""   // если задан — нужен второй клик для подтверждения
    property bool armed: false
    property color fg: Theme.onSurface
    signal clicked()

    implicitWidth: label.implicitWidth + 20
    implicitHeight: 32
    radius: height / 2
    color: armed ? Theme.error
         : ma.pressed ? Qt.alpha(Theme.primary, 0.12)
         : ma.containsMouse ? Qt.alpha(Theme.primary, 0.08) : "transparent"
    Behavior on color { ColorAnimation { duration: 120 } }

    Text {
        id: label
        anchors.centerIn: parent
        text: b.armed ? b.armedText : b.text
        color: b.armed ? Theme.onError : b.fg
        font.pixelSize: 12
    }
    Timer { id: t; interval: 3000; onTriggered: b.armed = false }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            if (b.armedText !== "" && !b.armed) { b.armed = true; t.restart(); return }
            b.armed = false
            b.clicked()
        }
    }
}
