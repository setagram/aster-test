import QtQuick
import Quickshell.Widgets

// Аватар пользователя: ~/.face.icon, затем ~/.face, иначе буква имени
ClippingRectangle {
    id: av
    property int size: 40
    property int idx: 0
    readonly property var paths: [Config.home + "/.face.icon", Config.home + "/.face"]
    width: size
    height: size
    radius: size / 2
    color: Theme.primary
    Image {
        anchors.fill: parent
        visible: status === Image.Ready
        asynchronous: true
        sourceSize: Qt.size(av.size * 2, av.size * 2)
        fillMode: Image.PreserveAspectCrop
        source: av.idx < av.paths.length ? "file://" + av.paths[av.idx] : ""
        onStatusChanged: if (status === Image.Error) av.idx++
    }
    Text {
        anchors.centerIn: parent
        visible: av.idx >= av.paths.length
        text: Config.user.slice(0, 1).toUpperCase()
        color: Theme.fgOnPrimary
        font.pixelSize: av.size * 0.45
        font.bold: true
    }
}
