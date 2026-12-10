import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import "../themes"

ToolButton {
    id: control
    property string iconPath: ""
    property string labelText: ""
    property real iconRotation: 0 

    implicitHeight: 32
    implicitWidth: labelText !== "" ? contentRow.implicitWidth + 18 : 32
    padding: 0

    icon.source: iconPath !== "" ? Qt.resolvedUrl(iconPath) : ""
    icon.width: 16
    icon.height: 16
    icon.color: Theme.textPrimary

    contentItem: Row {
        id: contentRow
        anchors.centerIn: parent
        spacing: 6

        IconImage {
            visible: control.iconPath !== ""
            source: control.icon.source
            sourceSize.width: 32
            sourceSize.height: 32
            width: control.icon.width
            height: control.icon.height
            color: control.icon.color
            anchors.verticalCenter: parent.verticalCenter

            rotation: control.iconRotation
            smooth: true
            antialiasing: true
            Behavior on rotation { NumberAnimation { duration: 250; easing.type: Easing.OutBack } }
        }

        Text {
            visible: control.labelText !== ""
            text: control.labelText
            color: Theme.textPrimary
            font.pixelSize: 12
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    background: Rectangle {
        radius: 8
        color: control.down ? Theme.border : (control.hovered ? Theme.surfaceHover : "transparent")
        Behavior on color { ColorAnimation { duration: 250 } }
    }
}
