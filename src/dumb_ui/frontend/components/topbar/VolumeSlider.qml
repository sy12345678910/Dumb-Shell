pragma ComponentBehavior: Bound

import QtQuick
import themes

SystemSlider {
    title: sysFacade.muted ? qsTr("Volume (muted)") : qsTr("Volume")
    iconPath: Theme.icon(
        (sysFacade.muted || sysFacade.volume === 0)
            ? "volume_off"
            : (sysFacade.volume < 50 ? "volume_low" : "volume_hight")
    )
    from: 0
    to: 100
    value: sysFacade.volume
    onValueEdited: function(newValue) {
        sysFacade.setVolume(Math.round(newValue))
    }
}
