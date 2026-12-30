pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes

Button {
    id: control
    property bool isPrimary: false

    implicitHeight: 32
    implicitWidth: Math.max(80, contentItem.implicitWidth + 24)
    hoverEnabled: true

    background: Rectangle {
        radius: 8
        color: {
            if (control.isPrimary) {
                return control.down ? Qt.darker(Theme.accent, 1.15)
                                    : (control.hovered ? Theme.accentHover : Theme.accent)
            }
            return control.down ? Qt.darker(Theme.surfaceHover, 1.1)
                                : (control.hovered ? Theme.surfaceHover : Theme.bg)
        }
        border.color: Theme.border
        border.width: control.isPrimary ? 0 : 1

        Behavior on color { ColorAnimation { duration: 120 } }
    }

    contentItem: Text {
        text: control.text
        font.pixelSize: Theme.scaledFont(12)
        font.family: Theme.resolvedFontFamily
        font.bold: control.isPrimary
        color: control.isPrimary ? Theme.textOnAccent : Theme.textPrimary
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
