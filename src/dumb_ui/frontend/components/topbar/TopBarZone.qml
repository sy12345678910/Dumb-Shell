pragma ComponentBehavior: Bound

import QtQuick
import themes

Item {
    id: zone

    property string zoneName: ""
    property var componentMap: ({})
    property var items: []

    implicitWidth: Math.max(slotRow.implicitWidth, 48)
    implicitHeight: 32
    width: implicitWidth
    height: implicitHeight

    Rectangle {
        anchors.fill: parent
        anchors.margins: -4
        radius: 6
        color: Theme.accent
        opacity: zoneDrop.containsDrag ? 0.15 : 0
        visible: opacity > 0
        border.color: Theme.accent
        border.width: 1
    }

    function draggedId() {
        const source = zoneDrop.drag.source
        return source ? source.objectName : ""
    }

    function slotChildren() {
        const result = []
        const children = slotRow.children
        for (let i = 0; i < children.length; ++i) {
            const child = children[i]
            if (typeof child.dropOffset === "number")
                result.push(child)
        }
        return result
    }

    function insertionIndex(dragX, skipId) {
        if (skipId === undefined)
            skipId = draggedId()
        let index = 0
        const children = slotChildren()
        for (let i = 0; i < children.length; ++i) {
            const child = children[i]
            if (child.objectName !== skipId && child.x + child.width / 2 < dragX)
                ++index
        }
        return index
    }

    function spreadItems(dragX) {
        const skipId = draggedId()
        const source = zoneDrop.drag.source as Item
        const gap = (source ? source.width : 30) + slotRow.spacing
        const index = insertionIndex(dragX)
        const children = slotChildren()
        let pos = 0
        for (let i = 0; i < children.length; ++i) {
            const child = children[i]
            if (child.objectName === skipId) {
                child.dropOffset = 0
                continue
            }
            child.dropOffset = pos >= index ? gap : 0
            ++pos
        }
    }

    function clearSpread() {
        const children = slotChildren()
        for (let i = 0; i < children.length; ++i)
            children[i].dropOffset = 0
    }

    DropArea {
        id: zoneDrop
        anchors.fill: parent
        keys: ["topbar-item"]

        onEntered: function(drag) {
            drag.accepted = true
            zone.spreadItems(drag.x)
        }

        onPositionChanged: function(drag) {
            drag.accepted = true
            zone.spreadItems(drag.x)
        }

        onExited: function() {
            zone.clearSpread()
        }

        onDropped: function(drop) {
            drop.accepted = true
            zone.clearSpread()
            const source = drop.source
            const itemId = source ? source.objectName : zone.draggedId()
            if (itemId === "")
                return

            const children = zone.slotChildren()
            for (let i = 0; i < children.length; ++i) {
                if (children[i].objectName === itemId)
                    children[i].dropHandled = true
            }
            topBarFacade.moveComponent(itemId, zone.zoneName, zone.insertionIndex(drop.x, itemId))
        }
    }

    Row {
        id: slotRow
        spacing: 6

        Repeater {
            model: zone.items
            delegate: TopBarSlot {
                required property var modelData
                itemId: modelData
                zoneName: zone.zoneName
                componentSource: zone.componentMap[modelData] || ""
            }
        }
    }
}
