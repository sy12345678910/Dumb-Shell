pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import themes
import ui_components

// Kept outside the network list: its rows are rebuilt on every scan, losing typed text.
ColumnLayout {
    id: form
    property string ssid: ""
    property bool rejected: false

    signal submitted(string ssid, string password)

    function submit() {
        if (pwd.text !== "") form.submitted(form.ssid, pwd.text)
    }

    spacing: 6
    onSsidChanged: { pwd.clear(); if (visible) pwd.forceActiveFocus() }
    onVisibleChanged: if (visible) pwd.forceActiveFocus()

    DumbLabel {
        Layout.fillWidth: true
        text: (form.rejected ? qsTr("Couldn't connect to %1") : qsTr("Password for %1")).arg(form.ssid)
        color: form.rejected ? Theme.danger : Theme.textSecondary
        font.pixelSize: Theme.scaledFont(11); elide: Text.ElideRight
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 6

        DumbTextField {
            id: pwd
            Layout.fillWidth: true; implicitHeight: 28
            placeholderText: qsTr("Password..."); echoMode: TextInput.Password
            onAccepted: form.submit()
        }
        DumbButton {
            text: qsTr("OK"); implicitWidth: 40; implicitHeight: 28
            onClicked: form.submit()
        }
    }
}
