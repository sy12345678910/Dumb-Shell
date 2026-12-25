import QtQuick
import themes

SystemSlider {
    title: sysFacade.muted ? qsTr("Гучність (вимк.)") : qsTr("Гучність")
    iconPath: (sysFacade.muted || sysFacade.volume === 0)
        ? "../../icons/volume_off.svg"
        : (sysFacade.volume < 50 ? "../../icons/volume_low.svg" : "../../icons/volume_hight.svg")
    from: 0
    to: 100
    value: sysFacade.volume
    onValueEdited: function(newValue) {
        sysFacade.setVolume(Math.round(newValue))
    }
}
