pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components

RowLayout {
    id: header
    spacing: 2

    property string titleText: ""
    property bool showTodayBtn: false

    signal prevClicked()
    signal nextClicked()
    signal todayClicked()

    DumbText {
        text: header.titleText
        color: Theme.textPrimary
        font.pixelSize: Theme.scaledFont(13)
        font.bold: true
        Layout.fillWidth: true 
    }

    ToolButton {
        id: todayButton
        visible: header.showTodayBtn
        implicitWidth: 22
        implicitHeight: 22
        padding: 0
        onClicked: header.todayClicked()

        contentItem: DumbText {
            text: "•"
            color: Theme.accent !== undefined ? Theme.accent : "#3b82f6"
            font.pixelSize: Theme.scaledFont(14)
            font.bold: true
            horizontalAlignment: DumbText.AlignHCenter
            verticalAlignment: DumbText.AlignVCenter
        }
        background: Rectangle {
            radius: 6
            color: todayButton.hovered ? Theme.surfaceHover : "transparent"
        }
    }

    ToolButton {
        id: prevButton
        implicitWidth: 22
        implicitHeight: 22
        padding: 0
        onClicked: header.prevClicked()

        contentItem: Text {
            text: "‹"
            color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(15)
            horizontalAlignment: DumbText.AlignHCenter
            verticalAlignment: DumbText.AlignVCenter
        }
        background: Rectangle {
            radius: 6
            color: prevButton.hovered ? Theme.surfaceHover : "transparent"
        }
    }

    ToolButton {
        id: nextButton
        implicitWidth: 22
        implicitHeight: 22
        padding: 0
        onClicked: header.nextClicked()

        contentItem: Text {
            text: "›"
            color: Theme.textPrimary
            font.pixelSize: Theme.scaledFont(15)
            horizontalAlignment: DumbText.AlignHCenter
            verticalAlignment: DumbText.AlignVCenter
        }
        background: Rectangle {
            radius: 6
            color: nextButton.hovered ? Theme.surfaceHover : "transparent"
        }
    }
}
