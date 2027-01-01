pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Window
import org.kde.layershell as LayerShell
import themes
import topbar
import chat
import "components" as Components

// Desktop + panel pair for one screen (Plasma-style containment).
QtObject {
    id: shell

    required property var targetScreen

    // Bottom desktop surface: never tiles, normal windows always open above it.
    readonly property Window desktopWindow: Window {
        id: desktop
        screen: shell.targetScreen
        visible: true
        color: Theme.bg
        title: "Dumb Shell"

        LayerShell.Window.scope: "dumb-shell-desktop"
        LayerShell.Window.layer: LayerShell.Window.LayerBottom
        LayerShell.Window.anchors: LayerShell.Window.AnchorTop
            | LayerShell.Window.AnchorBottom
            | LayerShell.Window.AnchorLeft
            | LayerShell.Window.AnchorRight
        LayerShell.Window.exclusionZone: -1
        LayerShell.Window.margins.top: Theme.panelHeight
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityOnDemand

        onClosing: function(close) {
            close.accepted = false
        }

        Components.ContextMenu {
            id: desktopMenu
        }

        Rectangle {
            anchors.fill: parent
            color: Theme.bg
        }

        ChatView {
            anchors.fill: parent
            anchors.margins: 12
            contextMenu: desktopMenu
        }
    }

    // Top panel surface: stays above windows and reserves the panel height at the top edge.
    readonly property Window panelWindow: Window {
        id: panel
        screen: shell.targetScreen
        visible: true
        height: Theme.panelHeight
        color: Theme.bg
        title: "Dumb Shell Bar"

        LayerShell.Window.scope: "dumb-shell-bar"
        LayerShell.Window.layer: LayerShell.Window.LayerTop
        LayerShell.Window.anchors: LayerShell.Window.AnchorTop
            | LayerShell.Window.AnchorLeft
            | LayerShell.Window.AnchorRight
        LayerShell.Window.exclusionZone: Theme.panelHeight
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityOnDemand

        onClosing: function(close) {
            close.accepted = false
        }

        Components.ContextMenu {
            id: panelMenu
        }

        TopBar {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            anchors.topMargin: 6
            anchors.bottomMargin: 6
            contextMenu: panelMenu
        }
    }
}
