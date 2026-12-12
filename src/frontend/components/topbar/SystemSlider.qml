import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Layouts
import "../../themes"

Popup {
    id: root

    property string title: ""
    property string iconPath: ""
    property real from: 0
    property real to: 100
    property real value: 0

    signal valueEdited(real newValue)

    width: 230
    padding: 12
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    background: Rectangle {
        radius: 12
        color: Theme.surface
        border.width: 1
        border.color: Theme.border
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            IconImage {
                visible: root.iconPath !== ""
                source: root.iconPath !== "" ? Qt.resolvedUrl(root.iconPath) : ""
                sourceSize.width: 24
                sourceSize.height: 24
                width: 16
                height: 16
                color: Theme.textPrimary
            }

            Label {
                text: root.title
                color: Theme.textPrimary
                font.pixelSize: 13
                font.bold: true
                Layout.fillWidth: true
            }

            Label {
                text: Math.round(slider.value) + "%"
                color: Theme.textSecondary
                font.pixelSize: 12
                font.bold: true
            }
        }

        Slider {
            id: slider
            Layout.fillWidth: true
            from: root.from
            to: root.to
            value: root.value
            stepSize: 1

            onMoved: root.valueEdited(value)

            background: Rectangle {
                x: slider.leftPadding
                y: slider.topPadding + slider.availableHeight / 2 - height / 2
                implicitWidth: 180
                implicitHeight: 6
                width: slider.availableWidth
                height: implicitHeight
                radius: 3
                color: Theme.border

                Rectangle {
                    width: slider.visualPosition * parent.width
                    height: parent.height
                    radius: 3
                    color: Theme.accent
                }
            }

            handle: Rectangle {
                x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                y: slider.topPadding + slider.availableHeight / 2 - height / 2
                implicitWidth: 16
                implicitHeight: 16
                radius: 8
                color: slider.pressed ? Theme.accentHover : Theme.accent
                border.width: 2
                border.color: Theme.surface
            }
        }
    }
}
