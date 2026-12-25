import QtQuick
import QtQuick.Layouts
import ui_components
import ".."

ColumnLayout {
    spacing: 14

    DynamicSettingsTab {
        Layout.fillWidth: true
        category: "system"
        headerTitle: qsTr("Система")
    }

    SettingRow {
        title: qsTr("Скинути налаштування")
        subtitle: qsTr("Повернути всі налаштування до значень за замовчуванням")
        DumbButton {
            text: qsTr("Скинути")
            isPrimary: true
            onClicked: {
                settingsFacade.resetToDefaults()
                settingsFacade.autoSave()
            }
        }
    }

    Item { Layout.fillHeight: true }
}
