import QtQuick

// Логотип Aster: цветок из 6 лепестков (контур) + сердцевина. Рисуется прямоугольниками, без эффектов.
Item {
    id: root
    property int size: 24
    property color color: Theme.primary
    width: size
    height: size

    Item {
        anchors.centerIn: parent
        width: 24
        height: 24
        scale: root.size / 24
        Repeater {
            model: 6
            Rectangle {
                x: 9.9
                y: 2.3
                width: 4.2
                height: 8.2
                radius: 2.1
                color: "transparent"
                border.width: 1.6
                border.color: root.color
                transform: Rotation { origin.x: 2.1; origin.y: 9.7; angle: index * 60 }
            }
        }
        Rectangle {
            x: 10.5
            y: 10.5
            width: 3
            height: 3
            radius: 1.5
            color: root.color
        }
    }
}
