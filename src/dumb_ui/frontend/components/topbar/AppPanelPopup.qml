pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import themes
import ui_components

ShellPopup {
    id: root
    width: 300

    property string filterText: ""

    readonly property var filteredApps: {
        const query = root.filterText.trim().toLowerCase()
        if (query === "")
            return sysFacade.apps
        const result = []
        const all = sysFacade.apps
        for (let i = 0; i < all.length; ++i) {
            if (all[i].name.toLowerCase().indexOf(query) >= 0)
                result.push(all[i])
        }
        return result
    }

    onOpened: {
        searchField.text = ""
        root.filterText = ""
        sysFacade.refreshApps()
        searchField.forceActiveFocus()
    }

    contentItem: ColumnLayout {
        spacing: 8

        DumbText {
            text: sysFacade.profileName !== "" ? sysFacade.profileName : qsTr("Applications")
            isHeader: true
            font.pixelSize: Theme.scaledFont(14)
            Layout.fillWidth: true
        }

        DumbTextField {
            id: searchField
            Layout.fillWidth: true
            placeholderText: qsTr("Search applications…")
            onTextChanged: root.filterText = text
        }

        ListView {
            id: appList
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 320)
            Layout.maximumHeight: 320
            clip: true
            spacing: 2
            model: root.filteredApps

            delegate: Rectangle {
                id: appDelegate
                required property var modelData
                readonly property var app: modelData

                width: appList.width
                height: 34
                radius: 6
                color: appMouse.containsMouse ? Theme.surfaceHover : "transparent"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    spacing: 10

                    Image {
                        visible: appDelegate.app.icon !== ""
                        source: appDelegate.app.icon !== "" ? "file://" + appDelegate.app.icon : ""
                        sourceSize.width: 32
                        sourceSize.height: 32
                        width: 18
                        height: 18
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                    }

                    DumbText {
                        Layout.fillWidth: true
                        text: appDelegate.app.name
                        font.pixelSize: Theme.scaledFont(12)
                        elide: Text.ElideRight
                    }
                }

                MouseArea {
                    id: appMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: {
                        sysFacade.launchApp(appDelegate.app.desktop_id)
                        root.close()
                    }
                }
            }
        }

        DumbLabel {
            visible: appList.count === 0
            Layout.fillWidth: true
            padding: 8
            text: sysFacade.apps.length === 0 ? qsTr("No applications") : qsTr("No applications found")
            color: Theme.textSecondary
            horizontalAlignment: Text.AlignHCenter
        }
    }
}
