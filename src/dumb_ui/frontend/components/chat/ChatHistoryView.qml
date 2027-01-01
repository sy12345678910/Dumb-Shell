pragma ComponentBehavior: Bound

import QtQuick
import themes
import ui_components

Item {
    id: root

    Component.onCompleted: chatFacade.refreshSessions()

    ListView {
        id: chatList
        anchors.centerIn: parent
        width: Math.min(parent.width - 32, 760)
        height: parent.height
        clip: true
        spacing: 10
        model: chatFacade.sessionsModel

        header: Item {
            width: chatList.width
            height: 44

            DumbLabel {
                anchors.centerIn: parent
                text: qsTr("Chat history")
                color: Theme.textPrimary
                font.pixelSize: Theme.scaledFont(15)
                font.bold: true
            }
        }

        delegate: Item {
            id: chatDelegate
            required property var model
            width: chatList.width
            height: 88


            SessionCard {
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(parent.width - 24, 360)
                sessionId: chatDelegate.model.sessionId
                title: chatDelegate.model.title
                modelName: chatDelegate.model.modelName
                updatedAt: chatDelegate.model.updatedAt
                onOpenRequested: sessionId => chatFacade.selectChat(sessionId)
                onDeleteRequested: sessionId => chatFacade.deleteChat(sessionId)
            }
        }

        footer: Item {
            width: chatList.width
            height: chatFacade.hasMoreSessions ? 44 : 0

            DumbButton {
                anchors.centerIn: parent
                visible: chatFacade.hasMoreSessions
                enabled: !chatFacade.busy
                text: qsTr("Load more chats")
                onClicked: chatFacade.loadMoreSessions()
            }
        }

        DumbLabel {
            anchors.centerIn: parent
            visible: chatFacade.sessionsCount === 0
            text: qsTr("No chats yet")
            color: Theme.textSecondary
        }
    }
}
