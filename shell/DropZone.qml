import QtQuick

// Область со списком плашек; принимает перетаскиваемые Chip
Rectangle {
    id: z
    property string zone            // dock | hub
    property string title
    property string hint
    property var items: []
    property Item overlay
    signal placed(string token, string origin, int from, int at)
    signal removed(int idx)
    signal addApp()

    implicitHeight: Math.max(130, flow.implicitHeight + 78)
    radius: 16
    color: Qt.alpha(Theme.surfaceContainer, 0.5)
    border.width: 1
    border.color: drop.containsDrag ? Theme.primary : Theme.outlineVariant

    Text { x: 16; y: 12; text: z.title; color: Theme.fg; font.pixelSize: 14; font.bold: true }
    Text { x: 16; y: 32; text: z.hint; color: Theme.fgDim; font.pixelSize: 11 }

    Flow {
        id: flow
        x: 16
        y: 58
        width: parent.width - 32
        spacing: 8
        Repeater {
            model: z.items
            Chip {
                required property string modelData
                required property int index
                token: modelData
                origin: z.zone
                idx: index
                overlay: z.overlay
                onRemoveClicked: z.removed(index)
            }
        }
        Btn {
            text: "+ приложение"
            fg: Theme.primary
            onClicked: z.addApp()
        }
    }

    DropArea {
        id: drop
        anchors.fill: parent
        keys: ["aster-chip"]
        onDropped: d => {
            const src = d.source
            let at = z.items.length, best = 1e9
            for (let i = 0; i < flow.children.length; i++) {
                const ch = flow.children[i]
                if (ch.idx === undefined || ch.idx < 0 || !ch.token) continue
                const p = ch.mapToItem(z, ch.width / 2, ch.height / 2)
                const dist = Math.hypot(p.x - d.x, p.y - d.y)
                if (dist < best) { best = dist; at = d.x < p.x ? ch.idx : ch.idx + 1 }
            }
            const token = src.token, origin = src.origin, from = src.idx
            Qt.callLater(() => z.placed(token, origin, from, at))
        }
    }
}
