pragma ComponentBehavior: Bound

import QtQuick
import themes

TopBarButton {
    id: volumeBtn
    iconPath: Theme.icon(
        (sysFacade.muted || sysFacade.volume === 0)
            ? "volume_off"
            : (sysFacade.volume < 50 ? "volume_low" : "volume_hight")
    )
    labelText: sysFacade.volume + "%"
    onClicked: volumePopup.openBelow(volumeBtn)

    VolumeSlider {
        id: volumePopup
    }
}
