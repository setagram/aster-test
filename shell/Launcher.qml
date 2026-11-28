import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Widgets
import "js/Search.js" as Search

// Умный лаунчер: приложения (рус/англ раскладка), калькулятор, команды после ">"
// Enter — запустить · Ctrl+Enter — команду в терминале · Tab — автодополнение · Esc — закрыть
Item {
    id: root
    property var apps: []
    property var cmds: []
    property string query: ""

    readonly property var results: compute(query, apps, cmds)

    function compute(qq, appList, cmdList) {
        const q = qq.trim()
        if (q.startsWith(">")) {
            const c = q.slice(1).trimStart()
            const out = c === "" ? [] : [{ kind: "cmd", text: c, label: "Выполнить: " + c }]
            if (c !== "" && !/\s/.test(c))
                Search.complete(c, cmdList, 6).forEach(m => out.push({ kind: "cmd", text: m, label: m }))
            return out
        }
        const out = []
        const v = Search.calc(q)
        if (v !== null) out.push({ kind: "calc", text: v, label: q + " = " + v })
        const found = q === "" ? Search.sortByName(appList) : Search.rank(q, appList, 40)
        found.forEach(a => out.push({ kind: "app", entry: a.entry, label: a.name, sub: a.generic }))
        return out
    }

    function activate(term) {
        const r = results[list.currentIndex]
        if (!r) return
        State.close()
        if (r.kind === "app") r.entry.execute()
        else if (r.kind === "calc") Quickshell.execDetached(["wl-copy", r.text])
        else if (term) Quickshell.execDetached([Config.commands.terminal, "-e", "sh", "-c", r.text])
        else Quickshell.execDetached(["sh", "-c", r.text])
    }

    function tabComplete() {
        if (!query.trim().startsWith(">")) return
        const r = results[list.currentIndex > 0 ? list.currentIndex : 1]
        if (r) input.text = ">" + r.text + " "
    }

    onQueryChanged: {
        list.currentIndex = 0
        if (query.trim().startsWith(">") && cmds.length === 0 && !cmdProc.running) cmdProc.running = true
    }

    Component.onCompleted: {
        apps = DesktopEntries.applications.values
            .filter(e => !e.noDisplay)
            .map(e => ({ name: e.name, generic: e.genericName || "", id: e.id, keywords: (e.keywords || []).join(" "), entry: e }))
        if (State.pendingText !== "") { input.text = State.pendingText; State.pendingText = "" }
        input.forceActiveFocus()
        input.cursorPosition = input.text.length
    }

    Process {
        id: cmdProc
        command: ["bash", "-c", "compgen -c | sort -u"]
        stdout: StdioCollector { onStreamFinished: root.cmds = text.split("\n").filter(x => x !== "") }
    }

    Rectangle {
        id: box
        anchors { top: parent.top; left: parent.left; right: parent.right; margins: 16 }
        height: 48
        radius: 24
        color: Theme.surfaceContainer
        border.width: 1
        border.color: Qt.alpha(Theme.primary, 0.5)

        Flower { anchors.left: parent.left; anchors.leftMargin: 16; anchors.verticalCenter: parent.verticalCenter; size: 20 }
        TextInput {
            id: input
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 48; rightMargin: 16 }
            color: Theme.onSurface
            selectionColor: Theme.primary
            selectedTextColor: Theme.onPrimary
            font.pixelSize: 16
            clip: true
            onTextChanged: root.query = text
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape) { State.close(); event.accepted = true }
                else if (event.key === Qt.Key_Down) { list.currentIndex = Math.min(list.count - 1, list.currentIndex + 1); event.accepted = true }
                else if (event.key === Qt.Key_Up) { list.currentIndex = Math.max(0, list.currentIndex - 1); event.accepted = true }
                else if (event.key === Qt.Key_Tab) { root.tabComplete(); event.accepted = true }
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                    root.activate(event.modifiers & Qt.ControlModifier); event.accepted = true
                }
            }
            Text {
                visible: input.text === ""
                text: "Приложения, 2+2, >команда"
                color: Theme.onSurfaceVariant
                font.pixelSize: 16
            }
        }
    }

    ListView {
        id: list
        anchors { top: box.bottom; bottom: parent.bottom; left: parent.left; right: parent.right; margins: 16; topMargin: 12 }
        clip: true
        spacing: 2
        model: root.results
        currentIndex: 0
        highlightMoveDuration: 0
        boundsBehavior: Flickable.StopAtBounds

        delegate: Rectangle {
            id: row
            required property var modelData
            required property int index
            width: list.width
            height: 48
            radius: 14
            color: ListView.isCurrentItem ? Qt.alpha(Theme.primary, 0.14) : "transparent"

            Item {
                id: ico
                anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                width: 32
                height: 32
                IconImage {
                    visible: row.modelData.kind === "app"
                    anchors.fill: parent
                    implicitSize: 32
                    source: row.modelData.kind === "app" ? Quickshell.iconPath(row.modelData.entry.icon, "application-x-executable") : ""
                }
                Text {
                    visible: row.modelData.kind !== "app"
                    anchors.centerIn: parent
                    text: row.modelData.kind === "calc" ? "=" : ">"
                    color: Theme.primary
                    font.pixelSize: 22
                    font.bold: true
                }
            }
            Column {
                anchors { left: ico.right; leftMargin: 12; right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                Text { width: parent.width; text: row.modelData.label; color: Theme.onSurface; font.pixelSize: 14; elide: Text.ElideRight }
                Text {
                    visible: text !== ""
                    width: parent.width
                    text: row.modelData.kind === "calc" ? "Enter — скопировать результат" : (row.modelData.sub || "")
                    color: Theme.onSurfaceVariant
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
            }
            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                onEntered: list.currentIndex = row.index
                onClicked: { list.currentIndex = row.index; root.activate(false) }
            }
        }
    }
}
