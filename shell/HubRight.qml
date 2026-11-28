import QtQuick
import Quickshell

// Правая половина хаба: поиск + настройки, уведомления, мини-панель пользователя
Item {
    id: root

    Row {
        id: top
        width: parent.width
        spacing: 8
        Rectangle {
            width: parent.width - 40 - 8
            height: 40
            radius: 20
            color: sm.containsMouse ? Qt.alpha(Theme.primary, 0.08) : Theme.surfaceContainer
            border.width: 1
            border.color: Theme.outlineVariant
            Text {
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: 16
                text: "Поиск приложений, команд, расчётов…"
                color: Theme.onSurfaceVariant
                font.pixelSize: 13
            }
            MouseArea {
                id: sm
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.IBeamCursor
                onClicked: State.mode = "launcher"
            }
        }
        Rectangle {
            width: 40
            height: 40
            radius: 20
            color: gm.containsMouse ? Qt.alpha(Theme.primary, 0.12) : Theme.surfaceContainer
            border.width: 1
            border.color: Theme.outlineVariant
            Text { anchors.centerIn: parent; text: "⚙"; color: Theme.onSurface; font.pixelSize: 18 }
            MouseArea {
                id: gm
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: { State.close(); State.run(Config.commands.settings) }
            }
        }
    }

    Row {
        id: nh
        anchors.top: top.bottom
        anchors.topMargin: 14
        width: parent.width
        Text {
            width: parent.width - clr.width
            anchors.verticalCenter: parent.verticalCenter
            text: "Уведомления"
            color: Theme.onSurface
            font.pixelSize: 14
            font.bold: true
        }
        Btn { id: clr; visible: Notifs.items.length > 0; text: "Очистить"; fg: Theme.primary; onClicked: Notifs.clearAll() }
    }

    ListView {
        id: list
        anchors.top: nh.bottom
        anchors.topMargin: 8
        anchors.bottom: bar.top
        anchors.bottomMargin: 10
        width: parent.width
        clip: true
        spacing: 8
        model: Notifs.items
        delegate: NotifCard {
            required property var modelData
            width: list.width
            n: modelData
        }
        Text {
            visible: list.count === 0
            anchors.centerIn: parent
            text: "Нет уведомлений"
            color: Theme.onSurfaceVariant
            font.pixelSize: 13
        }
    }

    ProfileBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
    }
}
