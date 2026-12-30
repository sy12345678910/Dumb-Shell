pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import themes

ScrollView {
    id: root
    implicitWidth: 260
    implicitHeight: 110
    clip: true

    property alias text: textArea.text
    property alias placeholderText: textArea.placeholderText
    property alias readOnly: textArea.readOnly
    property alias wrapMode: textArea.wrapMode

    background: FocusFrame {
        focused: textArea.activeFocus
    }

    TextArea {
        id: textArea
        font.pixelSize: Theme.scaledFont(12)
        font.family: Theme.resolvedFontFamily
        color: Theme.textPrimary
        placeholderTextColor: Theme.textSecondary
        wrapMode: TextEdit.Wrap
        selectByMouse: true
        padding: 10
        background: null 
    }

    ScrollBar.vertical: ScrollBar {
        policy: ScrollBar.AsNeeded
        contentItem: Rectangle {
            implicitWidth: 4
            radius: 2
            color: Theme.border
        }
    }
}
