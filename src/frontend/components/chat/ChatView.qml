pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"
import "../promptBox"

ColumnLayout {
    id: root

    spacing: 8

    StackLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: chatFacade.selectedSessionId === "" ? 0 : 1

        ChatHistoryView { Layout.fillWidth: true; Layout.fillHeight: true }
        ActiveChatView { Layout.fillWidth: true; Layout.fillHeight: true }
    }

    Label {
        visible: chatFacade.errorText !== ""
        Layout.fillWidth: true
        text: chatFacade.errorText
        color: Theme.textSecondary
    }

    PromptBox {
        Layout.fillWidth: true
        isRunning: chatFacade.busy
        onSubmitted: function(message, option1, option2) {
            if (chatFacade.selectedSessionId === "")
                chatFacade.createChat(message)
            else
                chatFacade.sendMessage(message)
        }
    }
}
