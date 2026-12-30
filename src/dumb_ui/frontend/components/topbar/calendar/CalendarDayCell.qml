pragma ComponentBehavior: Bound

import QtQuick
import themes
import ui_components

Rectangle {
    id: cell

    property int dayNumber: 1
    property bool isToday: false
    property bool isCurrentMonth: true

    implicitWidth: 26
    implicitHeight: 26
    radius: 6

    color: isToday
           ? (Theme.accent !== undefined ? Theme.accent : "#3b82f6")
           : (mouseArea.containsMouse ? Theme.surfaceHover : "transparent")

    Behavior on color { ColorAnimation { duration: 150 } }

    DumbText {
        anchors.centerIn: parent
        text: cell.dayNumber
        font.pixelSize: Theme.scaledFont(11)
        font.bold: cell.isToday
        color: cell.isToday ? "#ffffff" : Theme.textPrimary
        opacity: cell.isCurrentMonth ? 1.0 : 0.3
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true 
    }
}
