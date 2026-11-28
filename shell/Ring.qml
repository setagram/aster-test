import QtQuick
import QtQuick.Shapes

// Кольцо прогресса в духе MD3
Item {
    id: r
    property real value: 0
    property string label: ""
    property color color: Theme.primary
    property int size: 56
    width: size
    height: size
    Behavior on value { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }

    Shape {
        anchors.fill: parent
        layer.enabled: true
        layer.samples: 4
        ShapePath {
            strokeColor: Qt.alpha(Theme.onSurface, 0.12)
            strokeWidth: 5
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: r.width / 2; centerY: r.height / 2; radiusX: r.width / 2 - 4; radiusY: r.height / 2 - 4; startAngle: -90; sweepAngle: 359.9 }
        }
        ShapePath {
            strokeColor: r.color
            strokeWidth: 5
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: r.width / 2; centerY: r.height / 2; radiusX: r.width / 2 - 4; radiusY: r.height / 2 - 4; startAngle: -90; sweepAngle: Math.max(1, 359.9 * r.value) }
        }
    }
    Column {
        anchors.centerIn: parent
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: Math.round(r.value * 100); color: Theme.onSurface; font.pixelSize: 13; font.bold: true }
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: r.label; color: Theme.onSurfaceVariant; font.pixelSize: 9 }
    }
}
