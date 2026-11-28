import QtQuick
import Quickshell
import Quickshell.Widgets
import Quickshell.Services.Notifications

// Карточка уведомления (и в хабе, и в тостах)
Rectangle {
    id: card
    required property var n
    property bool compact: false
    signal dismissed()

    implicitHeight: col.implicitHeight + 20
    radius: 16
    color: Theme.surfaceContainer
    border.width: 1
    border.color: n.urgency === NotificationUrgency.Critical ? Theme.error : Theme.outlineVariant

    Row {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 10
        IconImage {
            implicitSize: 32
            source: card.n.image !== "" ? card.n.image : Quickshell.iconPath(card.n.appIcon, "dialog-information")
        }
        Column {
            id: col
            width: parent.width - 42
            spacing: 2
            Text { width: parent.width; text: card.n.appName; color: Theme.onSurfaceVariant; font.pixelSize: 10; elide: Text.ElideRight }
            Text { width: parent.width; text: card.n.summary; color: Theme.onSurface; font.pixelSize: 13; font.bold: true; elide: Text.ElideRight }
            Text {
                visible: card.n.body !== ""
                width: parent.width
                text: card.n.body
                color: Theme.onSurfaceVariant
                font.pixelSize: 12
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
                textFormat: Text.PlainText
            }
        }
    }
    MouseArea {
        anchors.fill: parent
        onClicked: { card.n.dismiss(); card.dismissed() }
    }
}
