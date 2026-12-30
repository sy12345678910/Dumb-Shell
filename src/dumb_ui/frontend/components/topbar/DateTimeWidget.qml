pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components
import "calendar"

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

            DumbText {
                text: Qt.formatTime(control.currentDate, "hh:mm")
                color: Theme.textPrimary
                font.pixelSize: Theme.scaledFont(12)
                font.bold: true
                Layout.alignment: Qt.AlignHCenter
            }

            DumbText {
                text: Qt.formatDate(control.currentDate, "dd.MM.yyyy") 
                color: Theme.textSecondary !== undefined ? Theme.textSecondary : Theme.textPrimary
                opacity: Theme.textSecondary !== undefined ? 1.0 : 0.7
                font.pixelSize: Theme.scaledFont(10)
                Layout.alignment: Qt.AlignHCenter
            }
        }
    }

    background: TopBarButtonBackground {
        hovered: control.hovered
        pressed: control.down
    }

    CalendarPopup {
        id: calendarPopup
        x: control.width - width
        y: control.height + 6
    }

    onClicked: calendarPopup.open()
}

