pragma ComponentBehavior: Bound

import QtQuick
import themes
import "settings"

TopBarButton {
    id: settingsBtn
    iconPath: Theme.icon("settings")
    onClicked: settingsPopup.visible ? settingsPopup.close() : settingsPopup.open()

    SettingsPopup {
        id: settingsPopup
        y: settingsBtn.height + 6
        x: settingsBtn.width - width
    }
}
