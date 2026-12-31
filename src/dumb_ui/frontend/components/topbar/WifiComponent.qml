pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    id: wifiBtn
    iconPath: Theme.icon("wifi")
    labelText: sysFacade.wifiEnabled ? "Wi-Fi" : qsTr("Wi-Fi off")
    onClicked: wifiPopup.openBelow(wifiBtn)

    WifiPopup {
        id: wifiPopup
    }
}
