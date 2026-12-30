pragma ComponentBehavior: Bound

import QtQuick
import themes

Text {
    property bool isHeader: false
    property bool isMuted: false

    color: isMuted ? Theme.textSecondary : Theme.textPrimary
    font.pixelSize: Theme.scaledFont(isHeader ? 14 : 12)
    font.family: Theme.resolvedFontFamily
    font.bold: isHeader
    elide: Text.ElideRight
}
