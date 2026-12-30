pragma ComponentBehavior: Bound

import QtQuick
import "settings"

Item {
    id: root

    readonly property var componentsMap: ({
        "workspaces": "WorkspacesComponent.qml",
        "active_window": "ActiveWindowComponent.qml",
        "clock": "DateTimeWidget.qml",
        "audio": "AudioComponent.qml",
        "wifi": "WifiComponent.qml",
        "brightness": "BrightnessComponent.qml",
        "terminal": "TerminalComponent.qml",
        "theme": "ThemeComponent.qml",
        "apps": "AppPanelComponent.qml",
        "settings": "SettingsComponent.qml",
        "power": "PowerComponent.qml"
    })

    property var contextMenu: null

    implicitHeight: bar.height

    Item {
        id: bar
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 32

        TopBarZone {
            id: leftZone
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            zoneName: "left"
            componentMap: root.componentsMap
            items: topBarFacade.left
        }

        TopBarZone {
            id: centerZone
            anchors.verticalCenter: parent.verticalCenter
            x: {
                const gap = 8
                const centered = (bar.width - implicitWidth) / 2
                const minX = leftZone.x + leftZone.width + gap
                const maxX = rightZone.x - implicitWidth - gap
                return Math.max(minX, Math.min(centered, maxX))
            }
            zoneName: "center"
            componentMap: root.componentsMap
            items: topBarFacade.center
        }

        TopBarZone {
            id: rightZone
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            zoneName: "right"
            componentMap: root.componentsMap
            items: topBarFacade.right
        }
    }

    SettingsPopup {
        id: topBarSettingsPopup
        y: bar.height + 6
        x: Math.max(0, root.width - width)
    }

    MouseArea {
        anchors.fill: parent
        z: -1
        acceptedButtons: Qt.RightButton
        onClicked: function(mouse) {
            if (root.contextMenu) {
                const pos = mapToItem(null, mouse.x, mouse.y)
                root.contextMenu.openForTopBar(function() {
                    topBarSettingsPopup.openTab("topbar")
                }, pos.x, pos.y)
            }
        }
    }
}
