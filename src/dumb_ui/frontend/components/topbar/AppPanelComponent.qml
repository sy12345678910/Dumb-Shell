pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    id: appBtn
    iconPath: Theme.icon("menu")
    onClicked: appPopup.visible ? appPopup.close() : appPopup.open()

    AppPanelPopup {
        id: appPopup
        y: appBtn.height + 6
        x: appBtn.width - width
    }
}
