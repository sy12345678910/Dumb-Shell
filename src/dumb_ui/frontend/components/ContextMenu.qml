pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components

Popup {
    id: popup
    width: 200
    padding: 4
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    property string contextType: "" // "text", "input", "topbar"

    background: Rectangle {
        color: Theme.surface
        radius: 8
        border.color: Theme.border
        border.width: 1
    }

    contentItem: ColumnLayout {
        spacing: 2

        // Copy action - for text or text input
        DumbToolButton {
            visible: popup.contextType === "text" || popup.contextType === "input"
            Layout.fillWidth: true
            implicitHeight: 32
            text: qsTr("Copy")
            onClicked: {
                if (typeof popup.copyCallback === "function") {
                    popup.copyCallback()
                }
                popup.close()
            }
        }

        // Paste action - for input fields
        DumbToolButton {
            visible: popup.contextType === "input"
            Layout.fillWidth: true
            implicitHeight: 32
            text: qsTr("Paste")
            onClicked: {
                if (typeof popup.pasteCallback === "function") {
                    popup.pasteCallback()
                }
                popup.close()
            }
        }

        // Separator
        Rectangle {
            visible: popup.contextType === "topbar"
            Layout.fillWidth: true
            height: 1
            color: Theme.border
            Layout.topMargin: 4
            Layout.bottomMargin: 4
        }

        // TopBar Settings action
        DumbToolButton {
            visible: popup.contextType === "topbar"
            Layout.fillWidth: true
            implicitHeight: 32
            text: qsTr("TopBar Settings")
            onClicked: {
                if (typeof popup.openSettingsCallback === "function") {
                    popup.openSettingsCallback()
                }
                popup.close()
            }
        }
    }

    // Callbacks to be set by parent
    property var copyCallback: null
    property var pasteCallback: null
    property var openSettingsCallback: null

    function openForText(copyCallback, x, y) {
        popup.contextType = "text"
        popup.copyCallback = copyCallback
        popup.x = x
        popup.y = y
        popup.open()
    }

    function openForInput(copyCallback, pasteCallback, x, y) {
        popup.contextType = "input"
        popup.copyCallback = copyCallback
        popup.pasteCallback = pasteCallback
        popup.x = x
        popup.y = y
        popup.open()
    }

    function openForTopBar(openSettingsCallback, x, y) {
        popup.contextType = "topbar"
        popup.openSettingsCallback = openSettingsCallback
        popup.x = x
        popup.y = y
        popup.open()
    }
}
