pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import promptBox
import ui_components

ColumnLayout {
    id: root

    property string pendingPromptText: ""
    property string pendingPromptModel: ""
    property var contextMenu: null
    // model name used per session_id for the in-flight prompt
    property var promptModels: ({})

    spacing: 8

    Connections {
        target: chatFacade

        // failed chat creation leaves no session: drop the unsent prompt
        function onChatCreateFailed() {
            root.pendingPromptText = ""
            root.pendingPromptModel = ""
        }

        function onSelectedSessionChanged() {
            if (chatFacade.selectedSessionId !== "" && root.pendingPromptText !== "") {
                const sessionId = chatFacade.selectedSessionId
                root.promptModels[sessionId] = root.pendingPromptModel
                coreFacade.sendPrompt(
                    sessionId,
                    root.pendingPromptText,
                    root.pendingPromptModel,
                    "ollama"
                )
                root.pendingPromptText = ""
                root.pendingPromptModel = ""
            }
        }
    }

    Connections {
        target: coreFacade

        function onStreamChunk(session_id, delta) {
            chatFacade.appendStreamChunk(session_id, delta, root.promptModels[session_id] || "")
        }

        function onPromptCompleted(session_id, content, action_json, error) {
            var modelName = root.promptModels[session_id] || ""
            delete root.promptModels[session_id]

            if (error !== "") {
                chatFacade.discardStreamChunk(session_id)
                return
            }

            var output = content !== "" ? content : action_json
            if (output !== "" && output !== "[]") {
                chatFacade.addAssistantMessage(
                    session_id,
                    output,
                    modelName,
                    action_json
                )
            }
        }
    }

    StackLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: chatFacade.selectedSessionId === "" ? 0 : 1

        ChatHistoryView {
            
        }
        ActiveChatView {
            contextMenu: root.contextMenu
        }
    }

    DumbLabel {
        visible: coreFacade.activityLog !== ""
        Layout.fillWidth: true
        text: qsTr("Agent actions")
        color: Theme.textSecondary
        font.pixelSize: Theme.scaledFont(11)
    }

    ScrollView {
        id: logScroll
        visible: coreFacade.activityLog !== ""
        Layout.fillWidth: true
        Layout.preferredHeight: 112
        Layout.minimumHeight: 112
        Layout.maximumHeight: 112
        clip: true

        background: Rectangle {
            radius: 8
            color: Theme.surface
            border.color: Theme.border
        }

        DumbTextArea {
            id: logArea
            readOnly: true
            // selectByMouse: true
            // wrapMode: TextArea.Wrap
            text: coreFacade.activityLog
            // color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(12)
            background: null

            onTextChanged: Qt.callLater(function() {
                const flickable = logScroll.contentItem
                if (flickable) {
                    flickable.contentY = Math.max(0, flickable.contentHeight - flickable.height)
                }
            })
        }
    }

    DumbLabel {
        visible: chatFacade.errorText !== "" || coreFacade.errorText !== ""
        Layout.fillWidth: true
        text: coreFacade.errorText !== "" ? coreFacade.errorText : chatFacade.errorText
        color: Theme.textSecondary
        elide: Text.ElideRight
    }

    PromptBox {
        Layout.fillWidth: true
        contextMenu: root.contextMenu
        isRunning: chatFacade.busy || coreFacade.isRunning
        
        onSubmitted: function(message, option1) {
            if (chatFacade.selectedSessionId === "") {
                root.pendingPromptText = message
                root.pendingPromptModel = option1
                chatFacade.createChat(message)
            } else {
                chatFacade.sendMessage(message)
                root.promptModels[chatFacade.selectedSessionId] = option1
                coreFacade.sendPrompt(chatFacade.selectedSessionId, message, option1, "ollama")
            }
        }
        onStopped: coreFacade.stop()
    }

    ApprovalDialog {}

}