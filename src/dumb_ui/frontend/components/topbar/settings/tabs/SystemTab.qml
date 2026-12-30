pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import ui_components
import ".."

ColumnLayout {
    spacing: 14

    DynamicSettingsTab {
        Layout.fillWidth: true
        category: "system"
        headerTitle: qsTr("System")
    }

    SettingRow {
        title: qsTr("Reset settings")
        subtitle: qsTr("Restore all settings to default values")
        DumbButton {
            text: qsTr("Reset")
            isPrimary: true
            onClicked: {
                settingsFacade.resetToDefaults()
                settingsFacade.autoSave()
            }
        }
    }

    Item { Layout.fillHeight: true }
}
