import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Services.Pam

// Экран блокировки: ext-session-lock (WlSessionLock) + PAM (сервис login).
// IPC: qs -c aster ipc call lock activate
// Esc только очищает поле. Если шелл упадёт во время блокировки — см. hypr/README.md (аварийный выход из TTY).
Scope {
    id: root
    property string status: ""
    property bool busy: false
    property string pending: ""

    function activate() {
        if (sl.locked) return
        status = ""
        busy = false
        pending = ""
        sl.locked = true
    }

    function submit(pw) {
        if (busy || pw === "") return
        busy = true
        pending = pw
        status = ""
        pam.start()
    }

    PamContext {
        id: pam
        config: "login"
        onPamMessage: {
            if (responseRequired) respond(root.pending)
        }
        onCompleted: result => {
            root.busy = false
            root.pending = ""
            if (result === PamResult.Success) sl.locked = false
            else root.status = "Неверный пароль"
        }
    }

    WlSessionLock {
        id: sl
        locked: false

        surface: Component {
            WlSessionLockSurface {
                color: Theme.surface

                SystemClock { id: clk; precision: SystemClock.Minutes }

                Column {
                    anchors.centerIn: parent
                    spacing: 6

                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatTime(clk.date, "HH:mm")
                        color: Theme.fg
                        font.pixelSize: 96
                        font.bold: true
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatDate(clk.date, "dddd, d MMMM")
                        color: Theme.fgDim
                        font.pixelSize: 18
                    }
                    Item { width: 1; height: 28 }
                    Avatar { anchors.horizontalCenter: parent.horizontalCenter; size: 88 }
                    Item { width: 1; height: 8 }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Config.user
                        color: Theme.fg
                        font.pixelSize: 18
                        font.bold: true
                    }
                    Item { width: 1; height: 8 }

                    Rectangle {
                        id: field
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 300
                        height: 48
                        radius: 24
                        color: Theme.surfaceContainer
                        border.width: 1
                        border.color: root.status !== "" ? Theme.error : Qt.alpha(Theme.primary, input.activeFocus ? 0.7 : 0.35)
                        opacity: root.busy ? 0.6 : 1

                        TextInput {
                            id: input
                            anchors.fill: parent
                            anchors.leftMargin: 22
                            anchors.rightMargin: 22
                            verticalAlignment: TextInput.AlignVCenter
                            echoMode: TextInput.Password
                            passwordCharacter: "•"
                            color: Theme.fg
                            font.pixelSize: 16
                            focus: true
                            enabled: !root.busy
                            Component.onCompleted: forceActiveFocus()
                            Keys.onPressed: event => {
                                if (event.key === Qt.Key_Escape) { text = ""; event.accepted = true }
                            }
                            onAccepted: root.submit(text)
                            Text {
                                visible: input.text === ""
                                text: "Пароль"
                                color: Theme.fgDim
                                font.pixelSize: 16
                            }
                            Connections {
                                target: root
                                function onStatusChanged() { if (root.status !== "") { input.text = ""; shake.restart() } }
                            }
                        }
                        SequentialAnimation {
                            id: shake
                            NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: -12; duration: 50 }
                            NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: 12; duration: 80 }
                            NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: -8; duration: 70 }
                            NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 }
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        height: 20
                        text: root.busy ? "Проверяю…" : root.status
                        color: root.busy ? Theme.fgDim : Theme.error
                        font.pixelSize: 13
                    }
                }
            }
        }
    }

    IpcHandler {
        target: "lock"
        function activate(): void { root.activate() }
    }
}
