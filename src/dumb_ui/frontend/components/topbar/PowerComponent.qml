pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    id: powerBtn
    iconPath: Theme.icon("power")
    onClicked: powerPopup.openBelow(powerBtn)

    PowerPopup {
        id: powerPopup
    }
}
