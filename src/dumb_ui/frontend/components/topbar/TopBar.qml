import QtQuick
import themes
import "calendar"
import "settings"

Row {
    id: root
    spacing: 6

    property string lastResponse: ""
    DateTimeWidget {
        id: dateTime
        onClicked: calendarPopup.visible ? calendarPopup.close() : calendarPopup.open()

        CalendarPopup {
            id: calendarPopup
            y: dateTime.height + 6
            x: dateTime.width - width
        }
    }

    TopBarButton {
        iconPath: "../../icons/terminal.svg"
        onClicked: sysFacade.startTerminalAt(sysFacade.homePath)
    }

    TopBarButton {
        iconPath: Theme.isDark ? "../../icons/dark_mode.svg" : "../../icons/light_mode.svg"
        iconRotation: Theme.isDark ? 0 : 180
        onClicked: {
            var isDark = !Theme.isDark
            Theme.isDark = isDark
            settingsFacade.setIsDark(isDark)
            settingsFacade.autoSave()
        }
    }

    TopBarButton {
        id: settingsBtn 
        iconPath: "../../icons/settings.svg"
        onClicked: settingsPopup.visible ? settingsPopup.close() : settingsPopup.open()
        
        SettingsPopup {
            id: settingsPopup
            y: settingsBtn.height + 6
            x: settingsBtn.width - width
        }
    }


    TopBarButton {
        id: brightnessBtn
        iconPath: "../../icons/brightness.svg"
        labelText: sysFacade.brightness + "%"
        onClicked: brightnessPopup.open()

        SystemSlider {
            id: brightnessPopup
            y: brightnessBtn.height + 6
            x: brightnessBtn.width - width
            title: qsTr("Яскравість")
            iconPath: "../../icons/brightness.svg"
            from: 5
            to: 100
            value: sysFacade.brightness
            onValueEdited: function(newValue) {
                sysFacade.setBrightness(Math.round(newValue))
            }
        }
    }

    TopBarButton {
        id: volumeBtn
        iconPath: (sysFacade.muted || sysFacade.volume === 0)
            ? "../../icons/volume_off.svg"
            : (sysFacade.volume < 50 ? "../../icons/volume_low.svg" : "../../icons/volume_hight.svg")
        labelText: sysFacade.volume + "%"
        onClicked: volumePopup.open()

        VolumeSlider {
            id: volumePopup
            y: volumeBtn.height + 6
            x: volumeBtn.width - width
        }
    }

    TopBarButton {
        id: wifiBtn
        iconPath: "../../icons/wifi.svg"
        labelText: sysFacade.wifiEnabled ? "Wi-Fi" : qsTr("Wi-Fi вимк.")
        onClicked: wifiPopup.open()

        WifiPopup {
            id: wifiPopup
            y: wifiBtn.height + 6
            x: wifiBtn.width - width
        }
    }

    TopBarButton {
        id: powerBtn
        iconPath: "../../icons/power.svg"
        onClicked: powerPopup.open()

        PowerPopup {
            id: powerPopup
            y: powerBtn.height + 6
            x: powerBtn.width - width
        }
    }


}
