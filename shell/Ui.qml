pragma Singleton
import QtQuick
import Quickshell

Singleton {
    property bool open: false
    property string mode: "hub"      // "hub" | "launcher"
    property string pendingText: ""  // символ, с которого начали печатать в хабе

    function toggle(m) {
        if (open && mode === m) { open = false; return }
        mode = m
        open = true
    }
    property bool settingsOpen: false

    function close() { open = false }
    function openSettings() { open = false; settingsOpen = true }
    function run(cmd) { Quickshell.execDetached(["sh", "-c", cmd]) }
}
