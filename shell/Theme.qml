pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Цвета MD3. Источник: ~/.cache/aster/colors.json (пишет matugen, см. bin/aster-theme).
// Пока файла нет, работает запасная палитра.
Singleton {
    id: root
    property color primary: a.primary
    property color onPrimary: a.onPrimary
    property color surface: a.surface
    property color surfaceContainer: a.surfaceContainer
    property color surfaceContainerHigh: a.surfaceContainerHigh
    property color outlineVariant: a.outlineVariant
    property color onSurface: a.onSurface
    property color onSurfaceVariant: a.onSurfaceVariant
    property color error: a.error
    property color onError: a.onError

    FileView {
        path: Quickshell.env("HOME") + "/.cache/aster/colors.json"
        watchChanges: true
        onFileChanged: reload()
        adapter: JsonAdapter {
            id: a
            property string primary: "#e9a1ca"
            property string onPrimary: "#4a2040"
            property string surface: "#161219"
            property string surfaceContainer: "#211e27"
            property string surfaceContainerHigh: "#2b2731"
            property string outlineVariant: "#39313c"
            property string onSurface: "#e8e0e8"
            property string onSurfaceVariant: "#cbc3cd"
            property string error: "#ffb4ab"
            property string onError: "#690005"
        }
    }
}
