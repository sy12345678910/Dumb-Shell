pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import themes
import ui_components

ShellPopup {
    id: root
    width: 280
    property int workspaceId: -1

    readonly property var windows: {
        const result = []
        const all = sysFacade.windows
        for (let i = 0; i < all.length; ++i) {
            if (all[i].workspace_id === root.workspaceId)
                result.push(all[i])
        }
        return result
    }

    onOpened: sysFacade.refreshWm()

    contentItem: ColumnLayout {
        spacing: 8

        DumbLabel {
            text: qsTr("Windows")
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(11)
            font.bold: true
            leftPadding: 6
        }

        ListView {
            id: windowList
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 200)
            clip: true
            spacing: 2
            model: root.windows

            delegate: Rectangle {
                id: windowDelegate
                required property var modelData
                readonly property var window: modelData

                width: windowList.width
                height: 30
                radius: 6
                color: window.is_focused
                    ? Theme.surfaceHover
                    : (windowMouse.containsMouse ? Theme.surfaceHover : "transparent")

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    spacing: 8

                    Image {
                        visible: windowDelegate.window.icon !== ""
                        source: windowDelegate.window.icon !== ""
                            ? "file://" + windowDelegate.window.icon
                            : ""
                        sourceSize.width: 32
                        sourceSize.height: 32
                        width: 16
                        height: 16
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                    }

                    DumbText {
                        Layout.fillWidth: true
                        text: windowDelegate.window.title || windowDelegate.window.app_id || ""
                        color: windowDelegate.window.is_focused ? Theme.accent : Theme.textPrimary
                        font.pixelSize: Theme.scaledFont(12)
                        elide: Text.ElideRight
                    }
                }

                MouseArea {
                    id: windowMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: {
                        sysFacade.focusWindow(windowDelegate.window.id)
                        root.close()
                    }
                }
            }
        }

        DumbLabel {
            visible: windowList.count === 0
            Layout.fillWidth: true
            padding: 8
            text: qsTr("No windows")
            color: Theme.textSecondary
            horizontalAlignment: Text.AlignHCenter
        }
    }
}
