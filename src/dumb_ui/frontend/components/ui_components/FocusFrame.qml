pragma ComponentBehavior: Bound

import QtQuick
import themes

Rectangle {
    property bool focused: false

    radius: 8
    color: Theme.bg
    border.color: focused ? Theme.accent : Theme.border
    border.width: 1
}