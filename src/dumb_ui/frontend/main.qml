pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import themes
import topbar
import chat
import "components" as Components


Window {
    id: mainWindow
    width: 1024
    height: 768
    visible: true
    color: Theme.bg
    title: "Dumb Shell"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint

    onClosing: function(close) {
        if (shellMode)
            close.accepted = false
    }

    Components.ContextMenu {
        id: globalContextMenu
    }

    Component.onCompleted: {
        Theme.isDark = settingsFacade.isDark
        Theme.fontScale = settingsFacade.fontScale
        Theme.fontFamily = settingsFacade.fontFamily
        Theme.applyAccentPreset(settingsFacade.accentPresets[settingsFacade.accentPreset])
        localization.setLocale(settingsFacade.language)
        settingsFacade.accentPresetChanged.connect(function(preset) {
            Theme.applyAccentPreset(settingsFacade.accentPresets[preset])
        })
        settingsFacade.isDarkChanged.connect(function() {
            Theme.isDark = settingsFacade.isDark
            Theme.applyAccentPreset(settingsFacade.accentPresets[settingsFacade.accentPreset])
        })
        settingsFacade.fontScaleChanged.connect(function() {
            Theme.fontScale = settingsFacade.fontScale
        })
        settingsFacade.fontFamilyChanged.connect(function() {
            Theme.fontFamily = settingsFacade.fontFamily
        })
        settingsFacade.languageChanged.connect(function(lang) {
            localization.setLocale(lang)
        })
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.bg
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12

        TopBar {
            id: topBar
            Layout.fillWidth: true
            contextMenu: globalContextMenu
        }

        ChatView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contextMenu: globalContextMenu
        }
    }

}
