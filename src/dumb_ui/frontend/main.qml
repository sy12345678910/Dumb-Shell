pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import "themes"
import "components/topbar"
import "components/chat"

Window {
    id: mainWindow
    width: 1024
    height: 768
    visible: true
    color: Theme.bg
    title: "Dumb Shell"

    Component.onCompleted: {
        Theme.isDark = snapshotFacade.loadTheme()
    }

    property string outputText: ""

    Rectangle {
        anchors.fill: parent
        color: Theme.bg
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12

        TopBar {
            id: topBar
            Layout.alignment: Qt.AlignRight
        }

        ChatView {
            Layout.fillWidth: true
            Layout.fillHeight: true
        }
    }
}
