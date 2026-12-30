pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    id: powerBtn
    iconPath: Theme.icon("power")
    onClicked: powerPopup.open()

    PowerPopup {
        id: powerPopup
        y: powerBtn.height + 6
        x: powerBtn.width - width
    }
}
