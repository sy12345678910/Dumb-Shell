import QtQuick
import themes
import "calendar"
import "settings"

Row {
    id: root
    spacing: 6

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
        iconPath: Theme.icon("terminal")
        onClicked: sysFacade.startTerminalAt(sysFacade.homePath)
    }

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


    TopBarButton {
        id: brightnessBtn
        iconPath: Theme.icon("brightness")
        labelText: sysFacade.brightness + "%"
        onClicked: brightnessPopup.open()

        SystemSlider {
            id: brightnessPopup
            y: brightnessBtn.height + 6
            x: brightnessBtn.width - width
            title: qsTr("Яскравість")
            iconPath: Theme.icon("brightness")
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
        iconPath: Theme.icon(
            (sysFacade.muted || sysFacade.volume === 0)
                ? "volume_off"
                : (sysFacade.volume < 50 ? "volume_low" : "volume_hight")
        )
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
        iconPath: Theme.icon("wifi")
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
        iconPath: Theme.icon("power")
        onClicked: powerPopup.open()

        PowerPopup {
            id: powerPopup
            y: powerBtn.height + 6
            x: powerBtn.width - width
        }
    }


}
