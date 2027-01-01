pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components


ColumnLayout {
    id: root

    spacing: 6

    property var contextMenu: null

    RowLayout {
        Layout.fillWidth: true

        ToolButton {
            text: "←"
            onClicked: chatFacade.clearSelectedChat()
        }

        DumbLabel {
            Layout.fillWidth: true
            text: chatFacade.selectedSessionTitle
            color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(14)
            font.bold: true
            elide: Text.ElideRight
        }
    }

    DumbButton {
        Layout.alignment: Qt.AlignHCenter
        visible: chatFacade.hasOlderMessages
        // A reload replaces the model, which would drop a streaming reply.
        enabled: !chatFacade.busy && !coreFacade.isRunning
        text: qsTr("Load older messages")
        onClicked: chatFacade.loadOlderMessages()
    }

    ListView {
        id: messagesView
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 8
        flickDeceleration: 10000
        maximumFlickVelocity: 5000
        model: chatFacade.messagesModel
        reuseItems: true

        delegate: MessageBubble {
            required property var model
            width: messagesView.width
            messageRole: model.messageRole
            content: model.content
            modelName: model.modelName
            contextMenu: root.contextMenu
        }

        // Tracked on user/programmatic scrolls: by the time new stream content
        // grows contentHeight, atYEnd is already false, so it cannot be read then.
        property bool followTail: true

        onContentYChanged: followTail = atYEnd

        onCountChanged: Qt.callLater(function() {
            messagesView.positionViewAtEnd()
        })

        Connections {
            target: chatFacade
            // Keep the reader in place; queued after the jump from onCountChanged.
            function onOlderMessagesLoaded(added) {
                Qt.callLater(function() {
                    messagesView.positionViewAtIndex(added, ListView.Beginning)
                })
            }
        }

        Connections {
            target: chatFacade.messagesModel
            function onDataChanged() {
                if (!messagesView.followTail)
                    return
                Qt.callLater(function() {
                    messagesView.positionViewAtEnd()
                })
            }
        }

        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: function(event) {
                const delta = event.pixelDelta.y !== 0
                    ? event.pixelDelta.y * 1.5
                    : event.angleDelta.y * 1.5
                const maxContentY = Math.max(0, messagesView.contentHeight - messagesView.height)

                if (delta !== 0 && maxContentY > 0) {
                    messagesView.contentY = Math.max(
                        0,
                        Math.min(maxContentY, messagesView.contentY - delta)
                    )
                    event.accepted = true
                }
            }
        }
    }
}
