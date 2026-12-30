pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    iconPath: Theme.icon(Theme.isDark ? "dark_mode" : "light_mode")
    iconRotation: Theme.isDark ? 0 : 180
    onClicked: {
        var isDark = !Theme.isDark
        Theme.isDark = isDark
        settingsFacade.setIsDark(isDark)
        settingsFacade.autoSave()
    }
}
