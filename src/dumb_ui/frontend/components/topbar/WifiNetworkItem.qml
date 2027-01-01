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

    signal connectClicked(string ssid)
    signal passwordClicked(string ssid)
    signal disconnectClicked(string ssid)

    height: row.implicitHeight + 12
    radius: 8
    color: network.active
        ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14)
        : (mouse.containsMouse ? Theme.surfaceHover : "transparent")

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.margins: 6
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

    MouseArea {
        id: mouse
        anchors.fill: parent; hoverEnabled: true; z: -1
        onClicked: {
            if (item.network.active) return
            if (item.network.saved || !item.network.secure)
                item.connectClicked(item.network.ssid)
            else
                item.passwordClicked(item.network.ssid)
        }
    }
}
