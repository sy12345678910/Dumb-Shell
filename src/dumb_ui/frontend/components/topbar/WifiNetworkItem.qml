pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components

Rectangle {
    id: item
    required property var modelData
    readonly property var network: modelData
    property bool expanded: false

    signal connectClicked(string ssid, string password)
    signal disconnectClicked(string ssid)
    signal toggleExpand(string ssid)

    height: col.implicitHeight + 12
    radius: 8
    color: network.active
        ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14)
        : (mouse.containsMouse ? Theme.surfaceHover : "transparent")

    ColumnLayout {
        id: col
        anchors.fill: parent
        anchors.margins: 6
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            DumbLabel {
                text: item.network.signal + "%"
                color: item.network.active ? Theme.accent : Theme.textSecondary
                font.pixelSize: Theme.scaledFont(11); font.bold: true
                Layout.preferredWidth: 32
            }
            DumbLabel {
                text: item.network.ssid
                color: item.network.active ? Theme.accent : Theme.textPrimary
                font.pixelSize: Theme.scaledFont(12); font.bold: item.network.active
                elide: DumbText.ElideRight; Layout.fillWidth: true
            }
            DumbLabel { visible: item.network.secure && !item.network.active; text: "🔒"; font.pixelSize: Theme.scaledFont(11) }
            ToolButton {
                visible: item.network.active
                text: "✕"; implicitWidth: 22; implicitHeight: 22
                onClicked: item.disconnectClicked(item.network.ssid)
            }
        }

        RowLayout {
            visible: item.expanded && !item.network.active
            Layout.fillWidth: true
            spacing: 6

            DumbTextField {
                id: pwd
                Layout.fillWidth: true; implicitHeight: 28
                placeholderText: qsTr("Password..."); echoMode: TextInput.Password
                onAccepted: { item.connectClicked(item.network.ssid, text); text = "" }
            }
            DumbButton {
                text: qsTr("OK"); implicitWidth: 40; implicitHeight: 28
                onClicked: { item.connectClicked(item.network.ssid, pwd.text); pwd.text = "" }
            }
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent; hoverEnabled: true; z: -1
        onClicked: {
            if (item.network.active) return
            if (item.network.saved || !item.network.secure)
                item.connectClicked(item.network.ssid, "")
            else
                item.toggleExpand(item.network.ssid)
        }
    }
}
