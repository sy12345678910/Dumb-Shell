pragma ComponentBehavior: Bound

import QtQuick
import themes
import ui_components

Item {
    id: root

    implicitWidth: wsRow.implicitWidth
    implicitHeight: 32
    width: implicitWidth
    height: implicitHeight

    Row {
        id: wsRow
        spacing: 4

        Repeater {
            model: sysFacade.workspaces
            delegate: Rectangle {
                id: wsDelegate
                required property var modelData

                width: wsText.implicitWidth + 14
                height: 24
                radius: 4
                color: modelData.is_active
                    ? Theme.accent
                    : (wsMouse.containsMouse ? Theme.surfaceHover : "transparent")

                DumbText {
                    id: wsText
                    anchors.centerIn: parent
                    text: wsDelegate.modelData.name
                    color: wsDelegate.modelData.is_active
                        ? Theme.textOnAccent
                        : Theme.textPrimary
                    font.pixelSize: Theme.scaledFont(11)
                    font.bold: wsDelegate.modelData.is_active
                }

                MouseArea {
                    id: wsMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton
                    onClicked: sysFacade.switchWorkspace(wsDelegate.modelData.id)
                }
            }
        }
    }

    WheelHandler {
        onWheel: function(event) {
            const workspaces = sysFacade.workspaces
            if (workspaces.length === 0)
                return
            let current = 0
            for (let i = 0; i < workspaces.length; ++i) {
                if (workspaces[i].is_active) {
                    current = i
                    break
                }
            }
            const next = event.angleDelta.y < 0
                ? (current + 1) % workspaces.length
                : (current - 1 + workspaces.length) % workspaces.length
            sysFacade.switchWorkspace(workspaces[next].id)
        }
    }
}
