import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import themes

ToolButton {
    id: control
    property string iconPath: ""
    property int iconSize: 16
    property bool colorizeIcon: true

    padding: 0
    implicitWidth: Math.max(32, contentRow.implicitWidth + (text.length > 0 ? 16 : 0))
    implicitHeight: 32
    hoverEnabled: true

    background: Rectangle {
        radius: 8
        color: {
            if (control.checked) return Theme.accent
            if (control.down) return Qt.darker(Theme.surfaceHover, 1.1)
            if (control.hovered) return Theme.surfaceHover
            return "transparent"
        }

        Behavior on color {
            ColorAnimation { duration: 100 }
        }
    }

    contentItem: Item {
        Row {
            id: contentRow
            anchors.centerIn: parent
            spacing: control.text.length > 0 && control.iconPath.length > 0 ? 6 : 0

            Item {
                visible: control.iconPath.length > 0
                width: control.iconSize
                height: control.iconSize
                anchors.verticalCenter: parent.verticalCenter

                Image {
                    id: iconImg
                    anchors.fill: parent
                    source: control.iconPath
                    sourceSize: Qt.size(control.iconSize, control.iconSize)
                    visible: !control.colorizeIcon
                }

                MultiEffect {
                    anchors.fill: iconImg
                    source: iconImg
                    visible: control.colorizeIcon
                    colorization: 1.0
                    colorizationColor: control.checked ? (Theme.isDark ? "#0D1117" : "#FFFFFF") : Theme.textPrimary
                }
            }

            Text {
                visible: control.text.length > 0
                text: control.text
                font.pixelSize: Theme.scaledFont(12)
                font.family: Theme.resolvedFontFamily
                font.bold: control.checked
                color: control.checked ? (Theme.isDark ? "#0D1117" : "#FFFFFF") : Theme.textPrimary
                anchors.verticalCenter: parent.verticalCenter
                elide: Text.ElideRight
            }
        }
    }
}
