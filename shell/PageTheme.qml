import QtQuick
import Quickshell

// Тема: единственный источник цветов — matugen из обоев
Item {
    id: pg
    property string status: ""
    property string path: ""

    function apply() {
        let p = path.trim()
        if (p === "") return
        if (p.startsWith("~")) p = Config.home + p.slice(1)
        Quickshell.execDetached([Config.home + "/.local/bin/aster-theme", p])
        status = "Запущено: цвета обновятся через пару секунд"
    }

    Column {
        x: 28
        y: 24
        width: pg.width - 56
        spacing: 8
        Text { text: "Тема из обоев"; color: Theme.primary; font.pixelSize: 15; font.bold: true }
        Text {
            width: parent.width
            text: "Цвета шелла считает matugen по картинке. Нужны matugen и (для установки обоев) swww или hyprpaper."
            color: Theme.fgDim
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }
        Fld { label: "Путь к картинке"; placeholder: "~/Pictures/wall.png"; value: pg.path; onEdited: v => pg.path = v }
        Btn {
            text: "Применить"
            fg: Theme.primary
            onClicked: pg.apply()
        }
        Text { text: pg.status; color: Theme.fgDim; font.pixelSize: 12 }
    }
}
