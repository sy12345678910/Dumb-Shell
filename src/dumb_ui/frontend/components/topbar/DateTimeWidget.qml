import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"

ToolButton {
    id: control
    property date currentDate: new Date()

    implicitHeight: 32
    implicitWidth: contentCol.implicitWidth + 18
    padding: 0

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: control.currentDate = new Date()
    }

    contentItem: Item {
        RowLayout {
            id: contentCol
            anchors.centerIn: parent
            spacing: 6

            Text {
                text: Qt.formatTime(control.currentDate, "hh:mm")
                color: Theme.textPrimary
                font.pixelSize: 12
                font.bold: true
                Layout.alignment: Qt.AlignHCenter
            }

            Text {
                text: Qt.formatDate(control.currentDate, "dd.MM.yyyy") 
                color: Theme.textSecondary !== undefined ? Theme.textSecondary : Theme.textPrimary
                opacity: Theme.textSecondary !== undefined ? 1.0 : 0.7
                font.pixelSize: 10
                Layout.alignment: Qt.AlignHCenter
            }
        }
    }

    background: Rectangle {
        radius: 8
        color: control.down ? Theme.border : (control.hovered ? Theme.surfaceHover : "transparent")
        Behavior on color { ColorAnimation { duration: 250 } }
    }
}

