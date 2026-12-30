pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components
import ".."

ColumnLayout {
    id: root
    spacing: 14

    readonly property var zoneIds: ["left", "center", "right", "hidden"]
    readonly property var zoneOptions: [
        { label: qsTr("Left"), value: "left" },
        { label: qsTr("Center"), value: "center" },
        { label: qsTr("Right"), value: "right" },
        { label: qsTr("Hidden"), value: "hidden" }
    ]
    readonly property var componentTitles: ({
        "workspaces": qsTr("Workspaces"),
        "active_window": qsTr("Active window"),
        "clock": qsTr("Clock"),
        "audio": qsTr("Audio"),
        "wifi": qsTr("Wi-Fi"),
        "brightness": qsTr("Brightness"),
        "terminal": qsTr("Terminal"),
        "theme": qsTr("Theme"),
        "settings": qsTr("Settings"),
        "apps": qsTr("Applications"),
        "power": qsTr("Power")
    })

    property var rows: []

    function zoneOf(itemId) {
        for (const zone of root.zoneIds)
            if (topBarFacade[zone].indexOf(itemId) >= 0)
                return zone
        return "hidden"
    }

    function rebuild() {
        const out = []
        for (const itemId in root.componentTitles)
            out.push({ itemId: itemId, title: root.componentTitles[itemId], zone: root.zoneOf(itemId) })
        root.rows = out
    }

    function moveItem(itemId, newZone) {
        const oldZone = root.zoneOf(itemId)
        if (newZone === oldZone)
            return
        let index = -1
        if (newZone !== "hidden" && oldZone !== "hidden") {
            const pos = topBarFacade[oldZone].indexOf(itemId)
            const len = topBarFacade[newZone].length
            index = Math.min(pos, Math.max(0, len - 1))
        }
        topBarFacade.moveComponent(itemId, newZone, index)
    }

    Component.onCompleted: rebuild()

    Connections {
        target: topBarFacade
        function onLayoutChanged() { root.rebuild() }
    }

    DumbText {
        text: qsTr("TopBar")
        isHeader: true
        font.pixelSize: Theme.scaledFont(16)
    }

    DumbText {
        text: qsTr("Choose a zone for each top bar widget")
        isMuted: true
        font.pixelSize: Theme.scaledFont(11)
    }

    ListView {
        id: listView
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredHeight: 350
        clip: true
        model: root.rows
        spacing: 12
        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AsNeeded
            contentItem: Rectangle {
                implicitWidth: 6
                radius: 3
                color: Theme.border
                opacity: 0.5
            }
        }
        delegate: SettingRow {
            id: rowDelegate
            required property var modelData

            width: listView.width
            title: rowDelegate.modelData.title

            DumbComboBox {
                id: zoneCombo
                model: root.zoneOptions
                textRole: "label"
                Layout.preferredWidth: 140
                currentIndex: root.zoneIds.indexOf(rowDelegate.modelData.zone)
                onActivated: function(index) {
                    if (index >= 0)
                        root.moveItem(rowDelegate.modelData.itemId, root.zoneOptions[index].value)
                }
            }
        }
    }
}
