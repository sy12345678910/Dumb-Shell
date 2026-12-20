pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"

Item {
    id: root

    required property string messageRole
    required property string content
    required property string modelName

    implicitHeight: bubble.height + 12

    RowLayout {
        width: parent.width
        spacing: 8

        Item { Layout.fillWidth: true; visible: root.messageRole !== "user" }

        ColumnLayout {
            id: bubble

            Layout.preferredWidth: 520
            Layout.maximumWidth: 520
            spacing: 4

            Label {
                visible: root.messageRole !== "user"
                text: root.modelName
                color: Theme.textSecondary
                font.pixelSize: 10
            }

            TextArea {
                Layout.fillWidth: true

                readOnly: true
                selectByMouse: true
                wrapMode: TextArea.Wrap
                text: root.content
                color: root.messageRole === "user" ? Theme.bg : Theme.textPrimary
                font.pixelSize: 13
                padding: 12

                implicitHeight: Math.max(72, contentHeight + topPadding + bottomPadding)

                background: Rectangle {
                    radius: 10
                    color: root.messageRole === "user" ? Theme.accent : Theme.surfaceHover
                }
            }
        }
        Item { Layout.fillWidth: true; visible: root.messageRole === "user" }
    }
}
