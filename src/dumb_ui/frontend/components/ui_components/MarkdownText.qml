pragma ComponentBehavior: Bound

import QtQuick
import themes

Text {
    id: root

    textFormat: Text.MarkdownText
    wrapMode: Text.Wrap
    color: Theme.textPrimary
    font.pixelSize: Theme.scaledFont(13)
    font.family: Theme.resolvedFontFamily
    lineHeight: 1.25
    // selectByMouse: true

    property bool elideOverflow: false

    onElideOverflowChanged: {
        root.elide = root.elideOverflow ? Text.ElideRight : Text.ElideNone
        root.maximumLineCount = root.elideOverflow ? 6 : 0
    }
}
