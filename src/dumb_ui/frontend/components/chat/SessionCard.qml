pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes
import ui_components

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
    hoverEnabled: true

    contentItem: Column {
        spacing: 5

        DumbText {
            text: root.title
            color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(14)
            font.bold: true
            elide: Text.ElideRight
            width: root.width - 48
        }

        DumbText {
            text: root.modelName
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(11)
            width: root.width - 48
        }

        DumbText {
            text: root.updatedAt
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(10)
        }
    }

    background: Rectangle {
        radius: 12
        color: (root.hovered || deleteButton.hovered) ? Theme.surfaceHover : Theme.surface
        border.width: 1
        border.color: (root.hovered || deleteButton.hovered) ? Theme.accent : Theme.border
    }

    DumbToolButton {
        id: deleteButton
        z: 1
        visible: root.hovered || deleteButton.hovered
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 6
        width: 28
        height: 28
        padding: 0
        text: "×"
        onClicked: root.deleteRequested(root.sessionId)
    }

    onClicked: root.openRequested(root.sessionId)
}
