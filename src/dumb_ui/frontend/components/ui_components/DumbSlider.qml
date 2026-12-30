pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes

ColumnLayout {
    id: root
    implicitWidth: 240
    spacing: 4

    property alias from: control.from
    property alias to: control.to
    property alias value: control.value
    property alias stepSize: control.stepSize
    property alias pressed: control.pressed
    signal moved()

    property string label: ""
    property int decimalPlaces: 1
    property bool showValue: true

    function formatValue(v) {
        return v.toFixed(decimalPlaces)
    }

    RowLayout {
        Layout.fillWidth: true
        visible: root.showValue || root.label !== ""

        DumbText {
            text: root.label
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(11)
            font.family: Theme.resolvedFontFamily
            visible: root.label !== ""
        }

        Item { Layout.fillWidth: true }

        DumbText {
            text: root.formatValue(control.value)
            color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(12)
            font.family: Theme.resolvedFontFamily
            font.bold: true
            visible: root.showValue
        }
    }

    Slider {
        id: control
        Layout.fillWidth: true
        implicitHeight: 24
        hoverEnabled: true
        padding: 0

        onMoved: root.moved()

        background: Rectangle {
            x: control.leftPadding + control.handle.width / 2
            y: control.topPadding + (control.availableHeight - height) / 2
            width: control.availableWidth - control.handle.width
            height: 6
            radius: 3
            color: Theme.surfaceHover
            border.color: Theme.border
            border.width: 1

            Rectangle {
                width: control.visualPosition * parent.width
                height: parent.height
                radius: 3
                color: control.pressed || control.hovered ? Theme.accentHover : Theme.accent

                Behavior on color { ColorAnimation { duration: 150 } }
            }
        }

        handle: Rectangle {
            x: control.leftPadding + control.visualPosition * (control.availableWidth - width)
            y: control.topPadding + (control.availableHeight - height) / 2
            implicitWidth: 18
            implicitHeight: 18
            radius: 9
            color: control.pressed || control.hovered ? Theme.accentHover : Theme.accent
            border.color: Theme.bg
            border.width: 2

            Behavior on color { ColorAnimation { duration: 150 } }
        }
    }
}
