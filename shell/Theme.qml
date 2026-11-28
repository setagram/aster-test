pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Цвета MD3. Источник: ~/.cache/aster/colors.json (пишет matugen, см. bin/aster-theme).
// Пока файла нет, работает запасная палитра.
Singleton {
    id: root
    property color primary: a.primary
    property color fgOnPrimary: a.fgOnPrimary
    property color surface: a.surface
    property color surfaceContainer: a.surfaceContainer
    property color surfaceContainerHigh: a.surfaceContainerHigh
    property color outlineVariant: a.outlineVariant
    property color fg: a.fg
    property color fgDim: a.fgDim
    property color error: a.error
    property color fgOnError: a.fgOnError

    FileView {
        path: Quickshell.env("HOME") + "/.cache/aster/colors.json"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        adapter: JsonAdapter {
            id: a
            property string primary: "#e9a1ca"
            property string fgOnPrimary: "#4a2040"
            property string surface: "#161219"
            property string surfaceContainer: "#211e27"
            property string surfaceContainerHigh: "#2b2731"
            property string outlineVariant: "#39313c"
            property string fg: "#e8e0e8"
            property string fgDim: "#cbc3cd"
            property string error: "#ffb4ab"
            property string fgOnError: "#690005"
        }
    }
}
