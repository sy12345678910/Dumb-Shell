pragma ComponentBehavior: Bound

import QtQuick
import themes
import ui_components

Item {
    id: slot

    property string itemId: ""
    property string zoneName: ""
    property string componentSource: ""
    property bool dropHandled: false
    property real dropOffset: 0
    property real originX: 0
    property real originY: 0
    readonly property bool dragging: dragHandler.active
    readonly property var loadedItem: loader.item

    objectName: itemId
    implicitWidth: loadedItem ? loadedItem.implicitWidth : 34
    implicitHeight: 32
    width: implicitWidth
    height: implicitHeight

    transform: Translate {
        x: slot.dropOffset
        Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    }

    Drag.active: dragHandler.active
    Drag.source: slot
    Drag.keys: ["topbar-item"]
    Drag.hotSpot.x: width / 2
    Drag.hotSpot.y: height / 2

    Rectangle {
        anchors.fill: parent
        radius: 6
        color: "transparent"
        border.color: Theme.accent
        border.width: 1
        opacity: slot.dragging ? 0.9 : 0
        visible: opacity > 0
    }

    Loader {
        id: loader
        anchors.centerIn: parent
        source: slot.componentSource
        active: slot.componentSource !== ""
    }

    Rectangle {
        anchors.fill: parent
        radius: 6
        visible: !loader.active
        color: "transparent"
        border.color: Theme.border
        border.width: 1

        DumbText {
            anchors.centerIn: parent
            text: slot.itemId
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(9)
        }
    }

    ShellPopup {
        id: slotMenu
        parent: slot
        x: 0
        y: slot.height + 4
        width: 120
        height: 44
        padding: 4

        DumbToolButton {
            anchors.fill: parent
            text: qsTr("Hide")
            onClicked: {
                slotMenu.close()
                topBarFacade.moveComponent(slot.itemId, "hidden", -1)
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.RightButton
        onClicked: slotMenu.open()
    }

    DragHandler {
        id: dragHandler
        target: slot

        onActiveChanged: {
            if (active) {
                slot.originX = slot.x
                slot.originY = slot.y
                slot.dropHandled = false
            } else {
                slot.Drag.drop()
                slot.z = 0
                if (!slot.dropHandled) {
                    slot.x = slot.originX
                    slot.y = slot.originY
                }
            }
        }
    }
}
