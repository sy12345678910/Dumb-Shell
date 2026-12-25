pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components

Popup {
    id: root

    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    closePolicy: Popup.NoAutoClose

    readonly property bool pending: coreFacade.hasPendingApproval

    width: 440
    padding: 16

    onPendingChanged: pending ? open() : close()
    Component.onCompleted: {
        if (pending)
            open()
    }

    onOpened: inputField.forceActiveFocus()
    onClosed: inputField.clear()

    function confirm() {
        coreFacade.resolveApproval(coreFacade.approvalActionId, true, inputField.text)
    }

    function reject() {
        coreFacade.resolveApproval(coreFacade.approvalActionId, false, "")
    }

    background: Rectangle {
        radius: 12
        color: Theme.surface
        border.width: 1
        border.color: Theme.border
    }

    contentItem: ColumnLayout {
        spacing: 10

        DumbLabel {
            Layout.fillWidth: true
            text: qsTr("Підтвердження дії")
            color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(14)
            font.bold: true
        }

        DumbLabel {
            Layout.fillWidth: true
            text: coreFacade.approvalTitle
            color: Theme.accent
            font.pixelSize: Theme.scaledFont(12)
            elide: Text.ElideRight
        }

        ScrollView {
            id: approvalScroll
            Layout.fillWidth: true
            Layout.preferredHeight: 110
            Layout.maximumHeight: 160
            clip: true

            DumbText {
                width: approvalScroll.width
                text: coreFacade.approvalDetails
                color: Theme.textSecondary
                font.pixelSize: Theme.scaledFont(11)
                font.family: "monospace"
                wrapMode: Text.WrapAnywhere
            }
        }

        DumbTextField {
            id: inputField
            Layout.fillWidth: true
            visible: coreFacade.approvalRequiresInput
            placeholderText: qsTr("Введіть значення (наприклад, пароль)...")
            echoMode: TextInput.Password
            onAccepted: root.confirm()
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Item { Layout.fillWidth: true }

            DumbButton {
                text: qsTr("Відхилити")
                onClicked: root.reject()
            }

            DumbButton {
                text: coreFacade.approvalRequiresInput ? qsTr("Надіслати") : qsTr("Підтвердити")
                isPrimary: true
                onClicked: root.confirm()
            }
        }
    }
}
