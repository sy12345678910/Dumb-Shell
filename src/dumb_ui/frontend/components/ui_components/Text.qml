import QtQuick
import "../../themes"

Text {
    property bool isHeader: false
    property bool isMuted: false

    color: isMuted ? Theme.textSecondary : Theme.textPrimary
    font.pixelSize: isHeader ? 14 : 12
    font.bold: isHeader
    elide: Text.ElideRight
}
