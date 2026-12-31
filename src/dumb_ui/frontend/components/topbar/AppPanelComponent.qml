pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    id: appBtn
    iconPath: Theme.icon("menu")
    onClicked: appPopup.visible ? appPopup.close() : appPopup.openBelow(appBtn)

    AppPanelPopup {
        id: appPopup
    }
}
