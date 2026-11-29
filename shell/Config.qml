pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Настройки: ~/.config/aster/config.json (правится руками, перечитывается на лету)
Singleton {
    id: root
    readonly property string home: Quickshell.env("HOME")
    readonly property string user: Quickshell.env("USER")
    readonly property string dir: home + "/.config/aster"

    property alias dock: adapter.dock
    property alias hub: adapter.hub
    property alias commands: adapter.commands

    FileView {
        path: root.dir + "/config.json"
        watchChanges: true
        onFileChanged: reload()
        onAdapterUpdated: writeAdapter()
        onLoadFailed: error => {
            if (error === FileViewError.FileNotFound) writeAdapter()
        }
        adapter: JsonAdapter {
            id: adapter
            property JsonObject dock: JsonObject {
                property int size: 44
                property int radius: 14
                property int margin: 8
                property int spacing: 6
                property real opacity: 0.78
                property real borderOpacity: 1.0
                property bool reserveSpace: true
                property bool showSeconds: false
                property bool showDate: false
                property string clockFormat: "HH:mm"
                // что показывать в доке и в каком порядке: app:<id> | tray | layout | clock | sep
                property list<string> items: ["sep", "app:firefox", "app:kitty", "app:org.kde.dolphin", "app:org.telegram.desktop", "tray", "layout", "clock"]
            }
            property JsonObject hub: JsonObject {
                property real opacity: 0.86
                property list<string> tiles: ["clock", "system", "app:firefox", "app:kitty", "app:org.kde.dolphin", "app:org.telegram.desktop"]
            }
            property JsonObject commands: JsonObject {
                property string suspend: "systemctl suspend"
                property string reboot: "systemctl reboot"
                property string poweroff: "systemctl poweroff"
                property string terminal: "kitty"
            }
        }
    }
}
