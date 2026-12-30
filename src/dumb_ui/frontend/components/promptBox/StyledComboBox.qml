pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import themes

pragma ComponentBehavior: Bound

ComboBox {
    id: combo

    implicitHeight: 32
    implicitWidth: Math.max(130, contentItem.implicitWidth + 36)
    font.pixelSize: Theme.scaledFont(12)
    font.family: Theme.resolvedFontFamily
    font.bold: true

    indicator: IconImage {
        x: combo.width - width - 8
        y: (combo.height - height) / 2
        source: Qt.resolvedUrl(Theme.icon("arrow_drop_down"))
        sourceSize.width: 24
        sourceSize.height: 24
        width: 16
        height: 16
        color: Theme.textSecondary
    }

    contentItem: Text {
        leftPadding: 10
        rightPadding: 26
        text: combo.displayText
        font: combo.font
        color: Theme.textPrimary
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: 8
        color: combo.down ? Theme.border : (combo.hovered ? Theme.surfaceHover : Theme.bg)
        border.width: 1
        border.color: combo.activeFocus || combo.popup.visible ? Theme.accent : Theme.border
    }

    delegate: ItemDelegate {
        id: itemDelegate
        required property int index
        required property var modelData
        width: combo.width
        height: 32
        highlighted: combo.highlightedIndex === itemDelegate.index

        contentItem: Text {
            text: itemDelegate.modelData
            color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(12)
            font.family: Theme.resolvedFontFamily
            font.bold: combo.currentIndex === itemDelegate.index
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: 6
            color: itemDelegate.highlighted || itemDelegate.hovered ? Theme.surfaceHover : "transparent"
        }
    }

    popup: Popup {
        y: combo.height + 4
        width: combo.width
        implicitHeight: Math.min(contentItem.implicitHeight + 8, 180)
        padding: 4

        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: combo.popup.visible ? combo.delegateModel : null
            currentIndex: combo.highlightedIndex
        }

        background: Rectangle {
            radius: 8
            color: Theme.surface
            border.width: 1
            border.color: Theme.border
        }
    }
}
