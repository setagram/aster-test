import QtQuick
import Quickshell

// Внешний вид дока и хаба
Flickable {
    id: pg
    contentHeight: col.implicitHeight + 48
    clip: true
    boundsBehavior: Flickable.StopAtBounds

    Column {
        id: col
        x: 28
        y: 24
        width: pg.width - 56
        spacing: 4

        Text { text: "Док"; color: Theme.primary; font.pixelSize: 15; font.bold: true; bottomPadding: 6 }
        Sld { label: "Размер кнопок"; from: 32; to: 72; value: Config.dock.size; suffix: " px"; onMoved: v => Config.dock.size = Math.round(v) }
        Sld { label: "Скругление"; from: 0; to: 32; value: Config.dock.radius; suffix: " px"; onMoved: v => Config.dock.radius = Math.round(v) }
        Sld { label: "Отступ от края экрана"; from: 0; to: 40; value: Config.dock.margin; suffix: " px"; onMoved: v => Config.dock.margin = Math.round(v) }
        Sld { label: "Расстояние между значками"; from: 0; to: 20; value: Config.dock.spacing; suffix: " px"; onMoved: v => Config.dock.spacing = Math.round(v) }
        Sld { label: "Прозрачность фона"; from: 0.1; to: 1; decimals: 2; value: Config.dock.opacity; onMoved: v => Config.dock.opacity = v }
        Sld { label: "Яркость обводки"; from: 0; to: 1; decimals: 2; value: Config.dock.borderOpacity; onMoved: v => Config.dock.borderOpacity = v }
        Tgl { label: "Резервировать место (окна не заезжают под док)"; checked: Config.dock.reserveSpace; onToggled: v => Config.dock.reserveSpace = v }
        Tgl { label: "Секунды в часах"; checked: Config.dock.showSeconds; onToggled: v => Config.dock.showSeconds = v }
        Tgl { label: "Дата под часами"; checked: Config.dock.showDate; onToggled: v => Config.dock.showDate = v }
        Fld { label: "Формат времени (Qt: HH:mm, h:mm AP)"; value: Config.dock.clockFormat; onEdited: v => Config.dock.clockFormat = v }

        Text { text: "Хаб"; color: Theme.primary; font.pixelSize: 15; font.bold: true; topPadding: 16; bottomPadding: 6 }
        Sld { label: "Прозрачность панели"; from: 0.3; to: 1; decimals: 2; value: Config.hub.opacity; onMoved: v => Config.hub.opacity = v }
    }
}
