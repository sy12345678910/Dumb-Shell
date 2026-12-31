pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    id: brightnessBtn
    iconPath: Theme.icon("brightness")
    labelText: sysFacade.brightness + "%"
    onClicked: {
        if (!brightnessPopup.visible)
            sysFacade.refreshBrightness()
        brightnessPopup.openBelow(brightnessBtn)
    }

    SystemSlider {
        id: brightnessPopup
        title: qsTr("Brightness")
        iconPath: Theme.icon("brightness")
        from: 5
        to: 100
        value: sysFacade.brightness
        onValueEdited: function(newValue) {
            sysFacade.setBrightness(Math.round(newValue))
        }
    }
}
