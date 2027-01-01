pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.impl
import QtQuick.Layouts
import themes
import ui_components

ShellPopup {
    id: root
    width: 280
    property string passwordSsid: ""
    property bool passwordRejected: false

    function askPassword(ssid, rejected) {
        passwordRejected = rejected
        passwordSsid = ssid
    }

    onOpened: {
        if (!passwordRejected) passwordSsid = "" // a failure stays until it is dealt with
        if (sysFacade.wifiEnabled) sysFacade.refreshWifi()
    }

    Connections {
        target: sysFacade
        function onWifiPasswordNeeded(ssid) { root.askPassword(ssid, true) }
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            IconImage {
                source: Theme.icon("wifi")
                width: 16; height: 16
                color: sysFacade.wifiEnabled ? Theme.accent : Theme.textSecondary
            }
            DumbLabel { text: "Wi-Fi"; color: Theme.textPrimary; font.bold: true; Layout.fillWidth: true }
            DumbSwitcher {
                checked: sysFacade.wifiEnabled
                onToggled: { root.askPassword("", false); sysFacade.toggleWifiRadio(checked) }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }

        DumbLabel {
            visible: !sysFacade.wifiEnabled
            Layout.fillWidth: true; padding: 12
            text: qsTr("Wi-Fi disabled"); color: Theme.textSecondary; horizontalAlignment: Text.AlignHCenter
        }

        ListView {
            visible: sysFacade.wifiEnabled
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 220)
            clip: true; spacing: 4
            model: sysFacade.networks

            delegate: WifiNetworkItem {
                width: ListView.view.width
                onPasswordClicked: (ssid) => root.askPassword(root.passwordSsid === ssid ? "" : ssid, false)
                onConnectClicked: (ssid) => { root.askPassword("", false); sysFacade.setWifi(ssid, "") }
                onDisconnectClicked: (ssid) => sysFacade.disconnect_from_wifi(ssid)
            }
        }

        WifiPasswordForm {
            Layout.fillWidth: true
            visible: sysFacade.wifiEnabled && ssid !== "" && ssid !== sysFacade.wifiSsid
            ssid: root.passwordSsid
            rejected: root.passwordRejected
            onSubmitted: (ssid, password) => {
                root.askPassword("", false)
                sysFacade.setWifi(ssid, password)
            }
        }

        DumbButton {
            visible: sysFacade.wifiEnabled && sysFacade.wifiSsid !== ""
            Layout.fillWidth: true
            implicitHeight: 30
            text: qsTr("Disconnect (%1)").arg(sysFacade.wifiSsid)
            onClicked: sysFacade.disconnect_from_wifi(sysFacade.wifiSsid)
        }
    }
}
