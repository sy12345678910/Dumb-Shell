import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"
import "settings/tabs"
import "settings"

Popup {
    id: popup
    width: 620
    height: 440
    padding: 1
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    readonly property color frameBorderColor: Theme.isDark ? "#444C56" : "#B8C0CC"

    readonly property var categories: [
        { name: "Загальні", icon: Theme.icon("settings") },
        { name: "Вигляд та Тема", icon: Theme.icon("dark_mode") },
        { name: "Звук і Екран", icon: Theme.icon("brightness") },
        { name: "Мережа", icon: Theme.icon("wifi") },
        { name: "Система і Логи", icon: Theme.icon("terminal") },
        { name: "Про оболонку", icon: Theme.icon("power") }
    ]

    background: Rectangle {
        color: Theme.surface
        radius: 12
        border.color: popup.frameBorderColor
        border.width: 1
    }

    contentItem: RowLayout {
        spacing: 0

        LeftBar {
            id: sidebar
            categories: popup.categories
            onRestartRequested: console.log("Restart UI triggered")
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 18
            currentIndex: sidebar.currentTab

            GeneralTab {}
            AppearanceTab {}
            // AudioDisplayTab {}
            // NetworkTab {}
            // SystemLogsTab {}
            // AboutTab {}
        }
    }
}
