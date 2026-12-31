pragma ComponentBehavior: Bound

import QtQuick
import themes
import "settings"

TopBarButton {
    id: settingsBtn
    iconPath: Theme.icon("settings")
    onClicked: settingsPopup.visible ? settingsPopup.close() : settingsPopup.openBelow(settingsBtn)

    SettingsPopup {
        id: settingsPopup
    }
}
