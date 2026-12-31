pragma ComponentBehavior: Bound

import QtQuick
import themes

// Single place that pushes settingsFacade values into Theme and localization.
// Instantiated once by each root window (main.qml, ShellMain.qml).
QtObject {
    id: root

    function applyAccentPreset(preset) {
        Theme.applyAccentPreset(settingsFacade.accentPresets[preset])
    }

    Component.onCompleted: {
        Theme.isDark = settingsFacade.isDark
        Theme.fontScale = settingsFacade.fontScale
        Theme.fontFamily = settingsFacade.fontFamily
        root.applyAccentPreset(settingsFacade.accentPreset)
        localization.setLocale(settingsFacade.language)
    }

    readonly property Connections facadeConnections: Connections {
        target: settingsFacade

        function onAccentPresetChanged(preset) { root.applyAccentPreset(preset) }

        function onIsDarkChanged() {
            Theme.isDark = settingsFacade.isDark
            root.applyAccentPreset(settingsFacade.accentPreset)
        }

        function onFontScaleChanged() { Theme.fontScale = settingsFacade.fontScale }

        function onFontFamilyChanged() { Theme.fontFamily = settingsFacade.fontFamily }

        function onLanguageChanged(lang) { localization.setLocale(lang) }
    }
}
