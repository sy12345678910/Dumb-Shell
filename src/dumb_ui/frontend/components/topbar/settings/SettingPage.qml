import QtQuick
import QtQuick.Layouts
import themes
import ui_components

ColumnLayout {
    id: root
    property string title: ""
    default property alias content: body.data

    spacing: 14

    DumbText {
        text: root.title
        isHeader: true
        font.pixelSize: Theme.scaledFont(16)
    }

    ColumnLayout {
        id: body
        spacing: 14
        Layout.fillWidth: true
        Layout.fillHeight: true
    }
}
