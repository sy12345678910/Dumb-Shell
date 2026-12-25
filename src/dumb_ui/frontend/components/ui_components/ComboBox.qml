import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl

import themes

ComboBox {
    id: control
    implicitHeight: 32
    implicitWidth: 140
    hoverEnabled: true
    font.bold: true

    background: Rectangle {
        radius: 8
        color: control.hovered ? Theme.surfaceHover : Theme.bg
        border.color: control.popup.visible ? Theme.accent : Theme.border
        border.width: 1
    }

    contentItem: Text {
        leftPadding: 10
        rightPadding: 24
        text: control.displayText
        font.pixelSize: Theme.scaledFont(12)
        font.family: Theme.resolvedFontFamily
        color: Theme.textPrimary
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: IconImage {
        x: control.width - width - 8
        y: (control.height - height) / 2
        source: Qt.resolvedUrl(Theme.icon("arrow_drop_down"))
        sourceSize.width: 24
        sourceSize.height: 24
        width: 16
        height: 16
        color: Theme.textSecondary
    }

    delegate: ItemDelegate {
        width: control.width - 8
        height: 30
        highlighted: control.highlightedIndex === index

        background: Rectangle {
            radius: 6
            color: highlighted ? Theme.accent : (hovered ? Theme.surfaceHover : "transparent")
        }

        contentItem: Text {
            text: {
                if (!control.textRole)
                    return modelData
                var data = (modelData !== undefined && modelData !== null) ? modelData : model
                if (data === undefined || data === null)
                    return ""
                var value = data[control.textRole]
                return value !== undefined ? value : data
            }
            color: highlighted ? (Theme.isDark ? "#0D1117" : "#FFFFFF") : Theme.textPrimary
            font.pixelSize: Theme.scaledFont(12)
            font.family: Theme.resolvedFontFamily
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    popup: Popup {
        y: control.height + 4
        width: control.width
        implicitHeight: contentItem.implicitHeight + 8
        padding: 4

        background: Rectangle {
            color: Theme.surface
            border.color: Theme.border
            border.width: 1
            radius: 8
        }

        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.popup.visible ? control.delegateModel : null
            currentIndex: control.highlightedIndex
        }
    }
}
