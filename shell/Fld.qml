import QtQuick

// Текстовое поле с подписью; edited() — по Enter или потере фокуса
Item {
    id: f
    property string label
    property string value
    property string placeholder: ""
    signal edited(string v)
    width: parent ? parent.width : 300
    height: 68

    Text { text: f.label; color: Theme.fg; font.pixelSize: 13 }
    Rectangle {
        y: 22
        width: parent.width
        height: 38
        radius: 12
        color: Theme.surfaceContainer
        border.width: 1
        border.color: inp.activeFocus ? Theme.primary : Theme.outlineVariant
        TextInput {
            id: inp
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            verticalAlignment: TextInput.AlignVCenter
            color: Theme.fg
            selectionColor: Theme.primary
            selectedTextColor: Theme.fgOnPrimary
            font.pixelSize: 13
            clip: true
            text: f.value
            onEditingFinished: f.edited(text)
            Text { visible: inp.text === "" && !inp.activeFocus; text: f.placeholder; color: Theme.fgDim; font.pixelSize: 13 }
        }
    }
}
