pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    iconPath: Theme.icon("wifi")
    labelText: sysFacade.wifiEnabled ? "Wi-Fi" : qsTr("Wi-Fi off")
    onClicked: wifiPopup.open()

    WifiPopup {
        id: wifiPopup
        y: parent.height + 6
        x: parent.width - width
    }
}
