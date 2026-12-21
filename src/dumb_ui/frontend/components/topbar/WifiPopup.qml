import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Layouts
import "../../themes"
import "."
import "../ui_components"

ShellPopup {
    id: root
    width: 280
    property string expandedSsid: ""

    onOpened: {
        expandedSsid = ""
        if (sysFacade.wifiEnabled) sysFacade.refreshWifi()
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            IconImage {
                source: Qt.resolvedUrl("../../icons/wifi.svg")
                width: 16; height: 16
                color: sysFacade.wifiEnabled ? Theme.accent : Theme.textSecondary
            }
            DumbLabel { text: "Wi-Fi"; color: Theme.textPrimary; font.bold: true; Layout.fillWidth: true }
            DumbSwitcher {
                checked: sysFacade.wifiEnabled
                onToggled: { root.expandedSsid = ""; sysFacade.toggleWifiRadio(checked) }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }

        DumbLabel {
            visible: !sysFacade.wifiEnabled
            Layout.fillWidth: true; padding: 12
            text: "Wi-Fi вимкнено"; color: Theme.textSecondary; horizontalAlignment: Text.AlignHCenter
        }

        ListView {
            visible: sysFacade.wifiEnabled
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 220)
            clip: true; spacing: 4
            model: sysFacade.networks

            delegate: WifiNetworkItem {
                width: ListView.view.width
                expanded: root.expandedSsid === modelData.ssid
                onToggleExpand: (ssid) => root.expandedSsid = (root.expandedSsid === ssid ? "" : ssid)
                onConnectClicked: (ssid, pwd) => { sysFacade.setWifi(ssid, pwd); root.expandedSsid = "" }
                onDisconnectClicked: (ssid) => sysFacade.disconnect_from_wifi(ssid)
            }
        }

        DumbButton {
            visible: sysFacade.wifiEnabled && sysFacade.wifiSsid !== ""
            Layout.fillWidth: true
            implicitHeight: 30
            text: "Відключити (" + sysFacade.wifiSsid + ")"
            onClicked: sysFacade.disconnect_from_wifi(sysFacade.wifiSsid)
        }
    }
}
