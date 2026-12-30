pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Layouts
import themes
import ui_components

ShellPopup {
    id: root

    property string title: ""
    property string iconPath: ""
    property real from: 0
    property real to: 100
    property real value: 0

    signal valueEdited(real newValue)

    width: 230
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

            DumbLabel {
                text: root.title
                color: Theme.textPrimary
                font.pixelSize: Theme.scaledFont(13)
                font.bold: true
                Layout.fillWidth: true
            }

            DumbLabel {
                text: Math.round(slider.value) + "%"
                color: Theme.textSecondary
                font.pixelSize: Theme.scaledFont(12)
                font.bold: true
            }
        }

        Slider {
            id: slider
            Layout.fillWidth: true
            from: root.from
            to: root.to
            stepSize: 1

            Binding {
                target: slider
                property: "value"
                value: root.value
                when: !slider.pressed
            }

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
