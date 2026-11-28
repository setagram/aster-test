pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

// Текущая раскладка из событий Hyprland (без опроса)
Singleton {
    id: root
    property string layout: ""

    function short(name) {
        const n = (name || "").toLowerCase()
        if (n.includes("russian")) return "RU"
        if (n.includes("english")) return "EN"
        return n.slice(0, 2).toUpperCase()
    }

    Process {
        running: true
        command: ["hyprctl", "devices", "-j"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const kb = JSON.parse(text).keyboards
                    const main = kb.find(k => k.main) || kb[0]
                    if (main) root.layout = root.short(main.active_keymap)
                } catch (e) {}
            }
        }
    }

    Connections {
        target: Hyprland
        function onRawEvent(ev) {
            if (ev.name === "activelayout") {
                const i = ev.data.indexOf(",")
                root.layout = root.short(ev.data.slice(i + 1))
            }
        }
    }
}
