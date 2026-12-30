pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes

Popup {
    padding: 12
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    background: Rectangle {
        radius: 12
        color: Theme.surface
        border.width: 1
        border.color: Theme.border
        Behavior on color { ColorAnimation { duration: 200 } }
    }
}
