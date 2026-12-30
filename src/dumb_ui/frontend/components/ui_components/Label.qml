pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes

Label {
    id: control
    property bool isBadge: false
    property bool isAccent: false
    property bool isMuted: false

    font.pixelSize: Theme.scaledFont(isBadge ? 11 : 12)
    font.family: Theme.resolvedFontFamily
    font.bold: isBadge || isAccent
    verticalAlignment: Text.AlignVCenter
    horizontalAlignment: isBadge ? Text.AlignHCenter : Text.AlignLeft
    elide: Text.ElideRight

    leftPadding: isBadge ? 8 : 0
    rightPadding: isBadge ? 8 : 0
    topPadding: isBadge ? 3 : 0
    bottomPadding: isBadge ? 3 : 0

    color: {
        if (isAccent) {
            return isBadge ? Theme.textOnAccent : Theme.accent
        }
        return isMuted ? Theme.textSecondary : Theme.textPrimary
    }

    background: Rectangle {
        visible: control.isBadge
        radius: 6
        color: control.isAccent ? Theme.accent : Theme.bg
        border.color: Theme.border
        border.width: control.isAccent ? 0 : 1
    }
}
