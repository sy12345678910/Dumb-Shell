pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes

TextField {
    id: control
    implicitHeight: 32
    implicitWidth: 160
    font.pixelSize: Theme.scaledFont(12)
    font.family: Theme.resolvedFontFamily
    color: Theme.textPrimary
    placeholderTextColor: Theme.textSecondary
    leftPadding: 10
    rightPadding: 10
    selectByMouse: true

    background: FocusFrame {
        focused: control.activeFocus
    }
}
