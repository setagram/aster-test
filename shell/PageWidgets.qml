import QtQuick
import Quickshell
import "js/Search.js" as Search

// Виджеты: перетаскивай плашки между «Доступно», «Док» и «Хаб», меняй порядок
Item {
    id: pg
    property string pickTarget: ""      // "" | dock | hub — для выбора приложения
    property string pickQuery: ""

    readonly property var dockOk: ["clock", "layout", "tray", "sep"]
    readonly property var hubOk: ["clock", "system"]
    readonly property var uniq: ["clock", "layout", "tray", "system"]

    function allowed(zone, token) {
        if (token.startsWith("app:")) return true
        return (zone === "dock" ? dockOk : hubOk).indexOf(token) >= 0
    }
    function listOf(zone) { return Array.from(zone === "dock" ? Config.dock.items : Config.hub.tiles) }
    function save(zone, arr) { if (zone === "dock") Config.dock.items = arr; else Config.hub.tiles = arr }

    function place(zone, token, origin, from, at) {
        if (!allowed(zone, token)) return
        const arr = listOf(zone)
        if (origin === zone) {
            const it = arr.splice(from, 1)[0]
            if (from < at) at--
            arr.splice(at, 0, it)
        } else {
            if (uniq.indexOf(token) >= 0 && arr.indexOf(token) >= 0) return
            if (token.startsWith("app:") && arr.indexOf(token) >= 0) return
            arr.splice(at, 0, token)
            if (origin === "dock" || origin === "hub") {
                const src = listOf(origin)
                src.splice(from, 1)
                save(origin, src)
            }
        }
        save(zone, arr)
    }
    function remove(zone, idx) { const a = listOf(zone); a.splice(idx, 1); save(zone, a) }

    // слой для перетаскиваемых плашек
    Item { id: overlay; anchors.fill: parent; z: 100 }

    Flickable {
        anchors.fill: parent
        contentHeight: col.implicitHeight + 48
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: col
            x: 28
            y: 24
            width: parent.width - 56
            spacing: 14

            DropZone {
                width: parent.width
                zone: "dock"
                title: "Док"
                hint: "Порядок слева направо после кнопки Aster. Тяни плашки, × — убрать."
                items: Config.dock.items
                overlay: overlay
                onPlaced: (t, o, f, a) => pg.place("dock", t, o, f, a)
                onRemoved: i => pg.remove("dock", i)
                onAddApp: { pg.pickQuery = ""; pg.pickTarget = "dock" }
            }
            DropZone {
                width: parent.width
                zone: "hub"
                title: "Хаб (левая половина)"
                hint: "Плитки: часы, CPU/RAM, ярлыки приложений."
                items: Config.hub.tiles
                overlay: overlay
                onPlaced: (t, o, f, a) => pg.place("hub", t, o, f, a)
                onRemoved: i => pg.remove("hub", i)
                onAddApp: { pg.pickQuery = ""; pg.pickTarget = "hub" }
            }

            Rectangle {
                width: parent.width
                height: pal.implicitHeight + 56
                radius: 16
                color: "transparent"
                border.width: 1
                border.color: Theme.outlineVariant
                Text { x: 16; y: 12; text: "Доступно"; color: Theme.fg; font.pixelSize: 14; font.bold: true }
                Text { x: 16; y: 32; text: "Перетащи в док или хаб (часы — в оба; CPU/RAM только в хаб; трей, раскладка, разделитель только в док)."; color: Theme.fgDim; font.pixelSize: 11 }
                Flow {
                    id: pal
                    x: 16
                    y: 56
                    width: parent.width - 32
                    spacing: 8
                    Repeater {
                        model: ["clock", "layout", "tray", "sep", "system"]
                        Chip {
                            required property string modelData
                            token: modelData
                            origin: "palette"
                            removable: false
                            overlay: overlay
                        }
                    }
                }
            }
        }
    }

    // выбор приложения
    Rectangle {
        visible: pg.pickTarget !== ""
        anchors.fill: parent
        color: Qt.alpha(Theme.surface, 0.92)
        z: 200
        onVisibleChanged: if (visible) { sq.text = ""; sq.forceActiveFocus() }
        MouseArea { anchors.fill: parent }

        property var apps: DesktopEntries.applications.values
            .filter(e => !e.noDisplay)
            .map(e => ({ name: e.name, generic: e.genericName || "", id: e.id, keywords: (e.keywords || []).join(" "), entry: e }))
        readonly property var shown: pg.pickQuery.trim() === "" ? Search.sortByName(apps) : Search.rank(pg.pickQuery, apps, 60)

        Rectangle {
            id: box
            anchors.centerIn: parent
            width: Math.min(460, parent.width - 48)
            height: Math.min(460, parent.height - 48)
            radius: 20
            color: Theme.surfaceContainer
            border.width: 1
            border.color: Theme.outlineVariant

            Text { x: 18; y: 14; text: "Добавить в " + (pg.pickTarget === "dock" ? "док" : "хаб"); color: Theme.fg; font.pixelSize: 14; font.bold: true }
            Btn { anchors.right: parent.right; anchors.rightMargin: 10; y: 8; text: "Закрыть"; onClicked: pg.pickTarget = "" }
            Rectangle {
                id: sf
                x: 14
                y: 48
                width: parent.width - 28
                height: 38
                radius: 12
                color: Theme.surface
                border.width: 1
                border.color: Theme.outlineVariant
                TextInput {
                    id: sq
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    verticalAlignment: TextInput.AlignVCenter
                    color: Theme.fg
                    font.pixelSize: 13
                    onTextChanged: pg.pickQuery = text
                    Text { visible: sq.text === ""; text: "Поиск (рус/англ)"; color: Theme.fgDim; font.pixelSize: 13 }
                }
            }
            ListView {
                anchors { top: sf.bottom; topMargin: 8; left: parent.left; right: parent.right; bottom: parent.bottom; margins: 14 }
                clip: true
                spacing: 2
                model: parent.parent.shown
                delegate: Rectangle {
                    required property var modelData
                    width: ListView.view.width
                    height: 38
                    radius: 10
                    color: am.containsMouse ? Qt.alpha(Theme.primary, 0.12) : "transparent"
                    Text { anchors.verticalCenter: parent.verticalCenter; x: 12; text: modelData.name; color: Theme.fg; font.pixelSize: 13 }
                    MouseArea {
                        id: am
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: {
                            const z = pg.pickTarget
                            pg.pickTarget = ""
                            pg.place(z, "app:" + modelData.id, "picker", -1, pg.listOf(z).length)
                        }
                    }
                }
            }
        }
    }
}
