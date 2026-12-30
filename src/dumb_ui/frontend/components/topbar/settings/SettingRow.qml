pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import themes
import ui_components

RowLayout {
    id: root
    property string title: ""
    property string subtitle: ""
    default property alias control: controlContainer.data

    Layout.fillWidth: true
    spacing: 12

    ColumnLayout {
        spacing: 2
        Layout.fillWidth: true

        DumbText {
            text: root.title
            Layout.fillWidth: true
        }
        DumbText {
            text: root.subtitle
            isMuted: true
            font.pixelSize: Theme.scaledFont(11)
            visible: root.subtitle !== ""
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }
    }

    RowLayout {
        id: controlContainer
        spacing: 8
    }
}
