pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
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
                text: qsTr("Історія чатів")
                color: Theme.textPrimary
                font.pixelSize: Theme.scaledFont(15)
                font.bold: true
            }
        }

        delegate: Item {
            required property var model
            width: chatList.width
            height: 88


            SessionCard {
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(parent.width - 24, 360)
                sessionId: model.sessionId
                title: model.title
                modelName: model.modelName
                updatedAt: model.updatedAt
                onOpenRequested: sessionId => chatFacade.selectChat(sessionId)
                onDeleteRequested: sessionId => chatFacade.deleteChat(sessionId)
            }
        }

        DumbLabel {
            anchors.centerIn: parent
            visible: chatFacade.sessionsCount === 0
            text: qsTr("Чатів ще немає")
            color: Theme.textSecondary
        }
    }
}
