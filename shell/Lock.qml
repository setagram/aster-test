import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Services.Pam

// Экран блокировки: ext-session-lock (WlSessionLock) + PAM, как у serpantinum, но проще.
// IPC: qs -c aster ipc call lock activate
//
// Безопасность на время тестов: lock.testMode = true -> экран сам разблокируется через
// lock.testSeconds секунд (на экране плашка TEST MODE). Выключи в config.json, когда убедишься,
// что пароль принимается. Esc НИЧЕГО не разблокирует (только очищает поле).
Scope {
    id: root
    property string status: ""
    property bool busy: false
    property string pending: ""
    property int left: Config.lock.testSeconds

    function activate() {
        if (sl.locked) return
        status = ""
        busy = false
        pending = ""
        left = Config.lock.testSeconds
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

    Timer {
        interval: 1000
        repeat: true
        running: sl.locked && Config.lock.testMode
        onTriggered: {
            root.left--
            if (root.left <= 0) sl.locked = false
        }
    }

    WlSessionLock {
        id: sl
        locked: false

        surface: Component {
            WlSessionLockSurface {
                color: Theme.surface

                SystemClock { id: clk; precision: SystemClock.Minutes }

                Text {
                    visible: Config.lock.testMode
                    anchors.top: parent.top
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.topMargin: 24
                    text: "TEST MODE — разблокируется через " + root.left + " с"
                    color: Theme.onError
                    font.pixelSize: 14
                    font.bold: true
                    padding: 8
                    Rectangle { z: -1; anchors.fill: parent; radius: 12; color: Theme.error }
                }

                Column {
                    anchors.centerIn: parent
                    spacing: 14
                    Flower { anchors.horizontalCenter: parent.horizontalCenter; size: 40 }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatTime(clk.date, "HH:mm")
                        color: Theme.onSurface
                        font.pixelSize: 72
                        font.bold: true
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Config.user
                        color: Theme.onSurfaceVariant
                        font.pixelSize: 16
                    }
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 300
                        height: 48
                        radius: 24
                        color: Theme.surfaceContainer
                        border.width: 1
                        border.color: root.status !== "" ? Theme.error : Qt.alpha(Theme.primary, 0.5)
                        opacity: root.busy ? 0.6 : 1

                        TextInput {
                            id: input
                            anchors.fill: parent
                            anchors.leftMargin: 20
                            anchors.rightMargin: 20
                            verticalAlignment: TextInput.AlignVCenter
                            echoMode: TextInput.Password
                            passwordCharacter: "•"
                            color: Theme.onSurface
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
                                color: Theme.onSurfaceVariant
                                font.pixelSize: 16
                            }
                            Connections {
                                target: root
                                function onStatusChanged() { if (root.status !== "") input.text = "" }
                            }
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: root.status
                        color: Theme.error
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
