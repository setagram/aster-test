import QtQuick

// Команды кнопок питания и терминал
Flickable {
    id: pg
    contentHeight: col.implicitHeight + 48
    clip: true
    boundsBehavior: Flickable.StopAtBounds

    Column {
        x: 28
        y: 24
        width: pg.width - 56
        spacing: 4
        Text { text: "Команды"; color: Theme.primary; font.pixelSize: 15; font.bold: true; bottomPadding: 6 }
        Fld { label: "Терминал (для Ctrl+Enter в лаунчере)"; value: Config.commands.terminal; onEdited: v => Config.commands.terminal = v }
        Fld { label: "Сон"; value: Config.commands.suspend; onEdited: v => Config.commands.suspend = v }
        Fld { label: "Перезагрузка"; value: Config.commands.reboot; onEdited: v => Config.commands.reboot = v }
        Fld { label: "Выключение"; value: Config.commands.poweroff; onEdited: v => Config.commands.poweroff = v }
        Text {
            width: parent.width
            topPadding: 8
            text: "Блокировка экрана встроенная (SUPER+L или кнопка Lock), её команда не настраивается."
            color: Theme.fgDim
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }
    }
}
