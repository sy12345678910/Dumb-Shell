pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import themes
import ui_components

Item {
    id: root

    required property string messageRole
    required property string content
    required property string modelName

    implicitHeight: messageBubble.implicitHeight + 12

    RowLayout {
        id: messageRow
        width: parent.width
        spacing: 8

        Item {
            Layout.fillWidth: true
            visible: root.messageRole !== "user"
        }

        Column {
            id: messageBubble
            Layout.maximumWidth: root.width * 0.75
            Layout.minimumWidth: Math.min(root.width * 0.75, 180)
            spacing: 4

            DumbText {
                visible: root.messageRole !== "user"
                text: root.modelName
                color: Theme.textSecondary
                font.pixelSize: Theme.scaledFont(10)
            }

            Rectangle {
                width: bubbleText.implicitWidth + 24
                height: bubbleText.implicitHeight + 16
                radius: 10
                color: root.messageRole === "user" ? Theme.accent : Theme.surfaceHover

                DumbText {
                    id: bubbleText
                    anchors.centerIn: parent
                    width: Math.min(root.width * 0.75 - 24, 520)
                    text: root.content
                    color: root.messageRole === "user" ? Theme.bg : Theme.textPrimary
                    font.pixelSize: Theme.scaledFont(13)
                    wrapMode: Text.Wrap
                }
            }
        }

        Item {
            Layout.fillWidth: true
            visible: root.messageRole === "user"
        }
    }
}
