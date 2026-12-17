pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import "../../themes"

ItemDelegate {
    id: root

    required property string sessionId
    required property string title
    required property string modelName
    required property string updatedAt

    signal openRequested(string sessionId)
    signal deleteRequested(string sessionId)

    implicitWidth: 360
    implicitHeight: 88

    contentItem: Column {
        spacing: 5

        Text {
            text: root.title
            color: Theme.textPrimary
            font.pixelSize: 14
            font.bold: true
            elide: Text.ElideRight
            width: root.width - 24
        }

        Text {
            text: root.modelName
            color: Theme.textSecondary
            font.pixelSize: 11
            width: root.width - 24
        }

        Text {
            text: root.updatedAt
            color: Theme.textSecondary
            font.pixelSize: 10
        }
    }

    background: Rectangle {
        radius: 12
        color: root.hovered ? Theme.surfaceHover : Theme.surface
        border.width: 1
        border.color: root.hovered ? Theme.accent : Theme.border

        ToolButton {
            visible: root.hovered
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 6
            text: "×"
            onClicked: root.deleteRequested(root.sessionId)
        }
    }

    onClicked: root.openRequested(root.sessionId)
}
