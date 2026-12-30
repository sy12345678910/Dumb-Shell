pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes

Switch {
    id: control
    implicitHeight: 24
    hoverEnabled: true

    indicator: Rectangle {
        implicitWidth: 40
        implicitHeight: 22
        x: control.leftPadding
        y: parent.height / 2 - height / 2
        radius: 11
        color: control.checked ? Theme.accent : Theme.bg
        border.color: Theme.border
        border.width: control.checked ? 0 : 1

        Behavior on color { ColorAnimation { duration: 150 } }

        Rectangle {
            x: control.checked ? parent.width - width - 3 : 3
            y: 3
            width: 16
            height: 16
            radius: 8
            color: control.checked ? Theme.textOnAccent : Theme.textSecondary

            Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.InOutQuad } }
        }
    }

    contentItem: Text {
        text: control.text
        font.pixelSize: Theme.scaledFont(12)
        font.family: Theme.resolvedFontFamily
        color: Theme.textPrimary
        verticalAlignment: Text.AlignVCenter
        leftPadding: control.indicator.width + control.spacing
    }
}
