pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Effects
import themes

Item {
    id: root
    property url source
    property color color: Theme.textPrimary
    property int size: 16

    implicitWidth: size
    implicitHeight: size

    Image {
        id: img
        anchors.fill: parent
        source: root.source
        sourceSize: Qt.size(root.size, root.size)
        visible: false 
        smooth: true
    }

    MultiEffect {
        anchors.fill: img
        source: img
        colorization: 1.0
        colorizationColor: root.color
    }
}
