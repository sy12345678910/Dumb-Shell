pragma ComponentBehavior: Bound

import QtQuick
import themes

Rectangle {
    property bool hovered: false
    property bool pressed: false

    radius: 8
    color: pressed ? Theme.border : (hovered ? Theme.surfaceHover : "transparent")
    Behavior on color { ColorAnimation { duration: 250 } }
}