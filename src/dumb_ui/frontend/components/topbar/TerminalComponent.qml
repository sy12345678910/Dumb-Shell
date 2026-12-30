pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    iconPath: Theme.icon("terminal")
    onClicked: sysFacade.startTerminalAt(sysFacade.homePath)
}
