pragma ComponentBehavior: Bound

import QtQuick
import themes
import ui_components

Item {
    id: root

    implicitWidth: Math.min(row.implicitWidth + 8, 260)
    implicitHeight: 32
    width: implicitWidth
    height: implicitHeight
    visible: sysFacade.activeWindow !== null

    readonly property int currentWorkspaceId: {
        const workspaces = sysFacade.workspaces
        for (let i = 0; i < workspaces.length; ++i) {
            if (workspaces[i].is_active)
                return workspaces[i].id
        }
        return -1
    }

    Row {
        id: row
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        spacing: 6

        Image {
            id: winIcon
            width: 18
            height: 18
            asynchronous: true
            fillMode: Image.PreserveAspectFit
            source: sysFacade.activeWindow && sysFacade.activeWindow.icon
                    ? "file://" + sysFacade.activeWindow.icon
                    : ""
            visible: status === Image.Ready
        }

        DumbText {
            id: winText
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, 252)
            text: sysFacade.activeWindow
                ? (sysFacade.activeWindow.title || sysFacade.activeWindow.app_id || "")
                : ""
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(12)
            elide: Text.ElideRight
        }
    }

    WindowsPopup {
        id: windowsPopup
        y: root.height + 6
        x: 0
        workspaceId: root.currentWorkspaceId
    }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton
        onClicked: windowsPopup.open()
    }
}
