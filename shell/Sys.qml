pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// CPU/RAM. Опрос идёт только пока открыт хаб.
Singleton {
    id: root
    property real cpu: 0
    property real ram: 0
    property var _prev: null

    function parse(t) {
        const lines = t.split("\n")
        const c = lines[0].trim().split(/\s+/).slice(1).map(Number)
        const idle = c[3] + (c[4] || 0)
        const total = c.reduce((a, b) => a + b, 0)
        if (_prev) {
            const dt = total - _prev.total, di = idle - _prev.idle
            if (dt > 0) cpu = Math.max(0, Math.min(1, 1 - di / dt))
        }
        _prev = { total: total, idle: idle }
        let mt = 0, ma = 0
        for (const l of lines) {
            if (l.startsWith("MemTotal")) mt = parseInt(l.split(/\s+/)[1])
            else if (l.startsWith("MemAvailable")) ma = parseInt(l.split(/\s+/)[1])
        }
        if (mt > 0) ram = 1 - ma / mt
    }

    Process {
        id: p
        command: ["sh", "-c", "head -n1 /proc/stat; grep -E '^(MemTotal|MemAvailable)' /proc/meminfo"]
        stdout: StdioCollector { onStreamFinished: root.parse(text) }
    }

    Timer {
        interval: 2000
        repeat: true
        triggeredOnStart: true
        running: State.open && State.mode === "hub"
        onTriggered: if (!p.running) p.running = true
    }
}
