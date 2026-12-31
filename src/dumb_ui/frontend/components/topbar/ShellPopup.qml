pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes

Popup {
    popupType: Popup.Window
    padding: 12
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    background: Rectangle {
        radius: 12
        color: Theme.surface
        border.width: 1
        border.color: Theme.border
        Behavior on color { ColorAnimation { duration: 200 } }
    }

    readonly property real anchorGap: 6

    // Opens below `anchor` (an Item that shares a parent with this popup).
    // Right-aligned to the anchor; flips to left-aligned when the right side has no room.
    function openBelow(anchor) {
        const overlay = Overlay.overlay
        const origin = anchor.mapToItem(overlay, 0, 0)
        const rightAligned = origin.x + anchor.width - width
        const preferredX = rightAligned >= 0 ? rightAligned : origin.x
        const clampedX = Math.max(0, Math.min(preferredX, overlay.width - width))
        const local = parent.mapFromItem(overlay, clampedX, origin.y + anchor.height + anchorGap)
        x = local.x
        y = local.y
        open()
    }

    // Opens at a window point (e.g. a click). Flips to the left of the point when there is no room on the right.
    function openAt(windowX, windowY) {
        const overlay = Overlay.overlay
        const preferredX = windowX + width <= overlay.width ? windowX : windowX - width
        x = Math.max(0, Math.min(preferredX, overlay.width - width))
        y = Math.max(0, Math.min(windowY, overlay.height - height))
        open()
    }
}
