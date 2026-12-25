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
    required property bool selected

    signal selectedRequested(string sessionId)

    height: 58
    leftPadding: 10
    rightPadding: 10

    onClicked: root.selectedRequested(root.sessionId)

    contentItem: Column {
        spacing: 3

        DumbText {
            width: root.width - 20
            text: root.title
            color: root.selected ? Theme.accent : Theme.textPrimary
            font.pixelSize: Theme.scaledFont(12)
            font.bold: true
            elide: Text.ElideRight
        }

        DumbText {
            width: root.width - 20
            text: root.modelName
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(10)
            elide: Text.ElideRight
        }
    }

    background: Rectangle {
        radius: 8
        color: root.selected
            ? Theme.surfaceHover
            : (root.hovered ? Theme.surfaceHover : "transparent")
    }
}
