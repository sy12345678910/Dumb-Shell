pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Layouts
import themes
import ui_components

RowLayout {
    id: root

    property alias text: inputField.text
    property string placeholderText: qsTr("Введіть повідомлення або команду...")
    property bool isRunning: false
    readonly property bool inputFocused: inputField.activeFocus

    signal submitRequested()
    signal stopRequested()

    readonly property bool canSubmit: inputField.text.trim().length > 0

    function clear() {
        inputField.clear()
    }

    function focusInput() {
        inputField.forceActiveFocus()
    }

    spacing: 8

    DumbTextField {
        id: inputField
        Layout.fillWidth: true
        implicitHeight: 36
        placeholderText: root.placeholderText
        placeholderTextColor: Theme.textSecondary
        color: Theme.textPrimary
        selectionColor: Theme.accent
        selectedTextColor: Theme.bg
        font.pixelSize: Theme.scaledFont(14)
        font.family: Theme.resolvedFontFamily
        verticalAlignment: TextInput.AlignVCenter
        leftPadding: 6
        rightPadding: 6
        background: null

        onAccepted: {
            if (!root.isRunning && root.canSubmit)
                root.submitRequested()
        }
    }

    DumbToolButton {
        id: actionButton
        implicitWidth: 32
        implicitHeight: 32
        padding: 0
        enabled: root.isRunning || root.canSubmit

        onClicked: {
            if (root.isRunning)
                root.stopRequested()
            else if (root.canSubmit)
                root.submitRequested()
        }

        contentItem: IconImage {
            anchors.centerIn: parent
            source: Qt.resolvedUrl(root.isRunning
                ? "../../icons/stop.svg"
                : "../../icons/send.svg"
                )
            sourceSize.width: 24
            sourceSize.height: 24
            width: 16
            height: 16
            color: actionButton.enabled ? Theme.accent : Theme.textSecondary
        }

        background: Rectangle {
            radius: 8
            color: actionButton.down
                ? Theme.border
                : (actionButton.hovered ? Theme.surfaceHover : "transparent")
        }
    }
}
