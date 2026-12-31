pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components


Item {
    id: root

    required property string messageRole
    required property string content
    required property string modelName
    property var contextMenu: null

    readonly property real maxBubbleWidth: Math.max(48, Math.min(width * 0.75, 520))

    implicitHeight: messageRow.implicitHeight

    RowLayout {
        id: messageRow
        width: parent.width
        spacing: 8

        Item { Layout.fillWidth: true; visible: root.messageRole !== "user" }

        ColumnLayout {
            id: bubble

            Layout.preferredWidth: Math.min(
                root.maxBubbleWidth,
                Math.max(48, messageText.implicitWidth + 24)
            )
            Layout.maximumWidth: root.maxBubbleWidth
            Layout.bottomMargin: 8
            spacing: 4

            DumbLabel {
                visible: root.messageRole !== "user"
                text: root.modelName
                color: Theme.textSecondary
                font.pixelSize: Theme.scaledFont(10)
            }

            Rectangle {
                Layout.fillWidth: true
                radius: 10
                color: root.messageRole === "user" ? Theme.accent : Theme.surfaceHover
                implicitHeight: Math.min(320, Math.max(48, messageText.implicitHeight + 24))
                clip: true

                ScrollView {
                    id: bubbleScroll
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true

                    DumbMarkdownText {
                        id: messageText
                        width: Math.min(implicitWidth, Math.max(1, root.maxBubbleWidth - 24))
                        text: root.content
                        color: root.messageRole === "user" ? Theme.bg : Theme.textPrimary

                        MouseArea {
                            anchors.fill: parent
                            acceptedButtons: Qt.RightButton
                            onClicked: function(mouse) {
                                const menu = root.contextMenu
                                if (menu) {
                                    const pos = mapToItem(null, mouse.x, mouse.y)
                                    menu.openForText(function() {
                                        copyHelper.text = root.content
                                        copyHelper.selectAll()
                                        copyHelper.copy()
                                    }, pos.x, pos.y)
                                }
                            }
                        }
                    }

                    TextEdit {
                        id: copyHelper
                        visible: false
                    }
                }
            }
        }
        Item { Layout.fillWidth: true; visible: root.messageRole === "user" }
    }
}
