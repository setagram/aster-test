import QtQuick

// Слайдер с подписью. moved() шлётся не чаще раза в 120 мс и при отпускании (чтобы не писать файл на каждый пиксель).
Item {
    id: s
    property string label
    property real from: 0
    property real to: 100
    property real value: 0
    property int decimals: 0
    property string suffix: ""
    property real shown: value
    signal moved(real v)

    width: parent ? parent.width : 300
    height: 52
    onValueChanged: if (!ma.pressed) shown = value

    function fmt(v) { return v.toFixed(decimals) + suffix }

    Text { text: s.label; color: Theme.fg; font.pixelSize: 13 }
    Text { anchors.right: parent.right; text: s.fmt(s.shown); color: Theme.fgDim; font.pixelSize: 13 }

    Rectangle {
        id: track
        y: 32
        width: parent.width
        height: 6
        radius: 3
        color: Qt.alpha(Theme.fg, 0.12)
        Rectangle {
            width: Math.max(0, Math.min(1, (s.shown - s.from) / (s.to - s.from))) * parent.width
            height: parent.height
            radius: 3
            color: Theme.primary
        }
        Rectangle {
            x: Math.max(0, Math.min(1, (s.shown - s.from) / (s.to - s.from))) * (parent.width - width)
            anchors.verticalCenter: parent.verticalCenter
            width: 18
            height: 18
            radius: 9
            color: Theme.primary
            border.width: ma.pressed ? 4 : 0
            border.color: Qt.alpha(Theme.fgOnPrimary, 0.25)
        }
    }
    Timer {
        id: throttle
        interval: 120
        onTriggered: s.moved(s.shown)
    }
    MouseArea {
        id: ma
        x: 0
        y: 22
        width: parent.width
        height: 28
        cursorShape: Qt.PointingHandCursor
        function setFrom(mx) {
            const k = Math.max(0, Math.min(1, mx / width))
            const p = Math.pow(10, s.decimals)
            s.shown = Math.round((s.from + k * (s.to - s.from)) * p) / p
            if (!throttle.running) throttle.start()
        }
        onPressed: mouse => setFrom(mouse.x)
        onPositionChanged: mouse => { if (pressed) setFrom(mouse.x) }
        onReleased: { throttle.stop(); s.moved(s.shown) }
    }
}
