pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"
import "../ui_components"

ColumnLayout {
    id: root

    spacing: 6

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
            font.pixelSize: 14
            font.bold: true
            elide: Text.ElideRight
        }
    }

    ListView {
        id: messagesView
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 8
        model: chatFacade.messagesModel

        delegate: MessageBubble {
            required property var model
            width: messagesView.width
            messageRole: model.messageRole
            content: model.content
            modelName: model.modelName
        }

        onCountChanged: Qt.callLater(function() {
            messagesView.positionViewAtEnd()
        })
    }
}
